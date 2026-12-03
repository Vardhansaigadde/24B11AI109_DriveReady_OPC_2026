"""
Day-9: CAPSTONE - Kirana AI agent on Telegram + Google Sheets + Gmail

Customers (on Telegram):
  - ask prices / stock / shop timings in English, Telugu or Hindi
  - order by TEXT or VOICE NOTE ("2 kilo atta, 3 paalu packets")
  - get a bill, confirm, and get notified when the owner approves
  - check their udhaar (credit) balance

Owner (on Telegram):
  - gets every new order with [Approve] [Reject] buttons + an email
  - /orders /stock /udhaar /report, or just chat: "how much did we sell today?"
  - gets a daily report on Telegram and Gmail at 9:30 PM

Data: Google Sheets (Inventory, Orders, Udhaar), from Day-4.

Run:  python Day-9/task.py
"""

import asyncio
import logging
import os
import re
import sys
from datetime import date, time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()
for var in ("GROQ_API_KEY", "TELEGRAM_BOT_TOKEN"):
    if not os.getenv(var):
        sys.exit(f"{var} not found in .env. See Day-9/README.md for setup.")

from langchain_core.messages import HumanMessage, ToolMessage  # noqa: E402
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update  # noqa: E402
from telegram.constants import ChatAction  # noqa: E402
from telegram.ext import (  # noqa: E402
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from agents import SHOP_NAME, customer_agent, owner_agent  # noqa: E402
from kirana_tools import get_store, low_stock_report, pending_orders, restock_order, sales_summary, udhaar_list  # noqa: E402
from notify import send_email, transcribe_voice  # noqa: E402

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("kirana")

OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID", "").strip()
IST = ZoneInfo("Asia/Kolkata")
ORDER_RE = re.compile(r"ORDER PLACED: (ORD\d+)")


def is_owner(update: Update) -> bool:
    return bool(OWNER_CHAT_ID) and str(update.effective_chat.id) == OWNER_CHAT_ID


def owner_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """The owner can switch to customer mode (/customermode) to test the shop like a customer."""
    return is_owner(update) and context.user_data.get("mode", "owner") == "owner"


def approve_buttons(order_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("Approve", callback_data=f"approve:{order_id}"),
        InlineKeyboardButton("Reject", callback_data=f"reject:{order_id}"),
    ]])


# ===============================================================
# COMMANDS
# ===============================================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or ""
    await update.message.reply_text(
        f"Namaskaram {name}! Welcome to {SHOP_NAME}.\n\n"
        "You can:\n"
        "- Ask prices: 'atta rate enti?'\n"
        "- Order by text or VOICE NOTE: '2 kg atta, 3 milk packets'\n"
        "- Ask timings, delivery, offers\n"
        "- Check your udhaar balance\n\n"
        "Free home delivery above Rs 300!")


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Your chat ID is {update.effective_chat.id}\n"
                                    "Put it in .env as OWNER_CHAT_ID if you are the shop owner.")


async def set_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    mode = "customer" if update.message.text.startswith("/customermode") else "owner"
    context.user_data["mode"] = mode
    await update.message.reply_text(f"Switched to {mode.upper()} mode.")


async def owner_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/orders /stock /udhaar /report - quick owner reports without using the LLM (instant, free)."""
    if not is_owner(update):
        await update.message.reply_text("This command is only for the shop owner.")
        return
    cmd = update.message.text.split()[0].lstrip("/").split("@")[0]
    if cmd == "orders":
        rows = await asyncio.to_thread(get_store().orders, "PENDING")
        if not rows:
            await update.message.reply_text("No pending orders.")
        for o in rows:
            await update.message.reply_text(
                f"{o['order_id']} | {o['customer_name']} | {o['phone']}\n{o['items']}\nRs {o['total']:g} | {o['address']}",
                reply_markup=approve_buttons(o["order_id"]))
    elif cmd == "stock":
        await update.message.reply_text(await asyncio.to_thread(low_stock_report.invoke, {}))
    elif cmd == "udhaar":
        await update.message.reply_text(await asyncio.to_thread(udhaar_list.invoke, {}))
    elif cmd == "report":
        report = await asyncio.to_thread(build_report)
        await update.message.reply_text(report)
        sent = await asyncio.to_thread(send_email, f"{SHOP_NAME} - report {date.today()}", report)
        await update.message.reply_text("Report emailed." if sent else "Email not configured (see README).")


# ===============================================================
# MESSAGES (text and voice)
# ===============================================================
async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await handle_message(update, context, update.message.text)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    try:
        file = await context.bot.get_file(update.message.voice.file_id)
        audio = bytes(await file.download_as_bytearray())
        text = await asyncio.to_thread(transcribe_voice, audio)
    except Exception as e:
        log.exception("Voice transcription failed: %s", e)
        await update.message.reply_text("Sorry, I couldn't understand the voice note. Please type it.")
        return
    await update.message.reply_text(f"I heard: \"{text}\"")
    await handle_message(update, context, text)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    chat_id = str(update.effective_chat.id)
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)

    as_owner = owner_mode(update, context)
    agent = owner_agent if as_owner else customer_agent
    config = {"configurable": {
        "thread_id": f"{'owner' if as_owner else 'customer'}-{chat_id}",
        "customer_id": chat_id,
        "customer_name": update.effective_user.full_name,
    }}
    try:
        result = await agent.ainvoke({"messages": [HumanMessage(text)]}, config)
    except Exception as e:
        log.exception("Agent failed: %s", e)
        await update.message.reply_text("Sorry, I'm having trouble right now. Please try again in a minute.")
        return

    messages = result["messages"]
    await update.message.reply_text(messages[-1].content or "Sorry, could you say that again?")

    # Did the agent place an order in this turn? -> tell the owner
    last_human = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    for msg in messages[last_human + 1:]:
        if isinstance(msg, ToolMessage):
            match = ORDER_RE.search(str(msg.content))
            if match:
                await notify_owner_new_order(context, match.group(1))


async def notify_owner_new_order(context: ContextTypes.DEFAULT_TYPE, order_id: str):
    order = await asyncio.to_thread(get_store().get_order, order_id)
    if not order:
        return
    text = (f"NEW ORDER {order_id}\n"
            f"Customer: {order['customer_name']} | {order['phone']}\n"
            f"Address: {order['address']}\n"
            f"Items: {order['items']}\n"
            f"Total: Rs {order['total']:g}")
    if OWNER_CHAT_ID:
        await context.bot.send_message(int(OWNER_CHAT_ID), text, reply_markup=approve_buttons(order_id))
    else:
        log.warning("OWNER_CHAT_ID not set; owner was not notified of %s", order_id)
    await asyncio.to_thread(send_email, f"New order {order_id} - Rs {order['total']:g}", text)


# ===============================================================
# OWNER BUTTONS: Approve / Reject
# ===============================================================
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if str(query.from_user.id) != OWNER_CHAT_ID:
        return
    action, order_id = query.data.split(":", 1)
    store = get_store()
    order = await asyncio.to_thread(store.get_order, order_id)
    if not order or order["status"] != "PENDING":
        await query.edit_message_text(f"{order_id} is already {order['status'] if order else 'missing'}.")
        return

    if action == "approve":
        await asyncio.to_thread(store.set_order_status, order_id, "APPROVED")
        customer_msg = (f"Your order {order_id} (Rs {order['total']:g}) is CONFIRMED! "
                        "It will be delivered within 30 minutes. Thank you!")
    else:
        await asyncio.to_thread(store.set_order_status, order_id, "REJECTED")
        await asyncio.to_thread(restock_order, order_id)
        customer_msg = (f"Sorry, we can't deliver order {order_id} right now. "
                        "Please call the shop or send a new order.")

    label = "APPROVED" if action == "approve" else "REJECTED"
    await query.edit_message_text(f"{query.message.text}\n\n-> {label}")
    try:
        await context.bot.send_message(int(order["customer_id"]), customer_msg)
    except Exception as e:   # e.g. orders placed from the console have no Telegram chat
        log.warning("Could not message customer %s: %s", order["customer_id"], e)


# ===============================================================
# DAILY REPORT (Telegram + Gmail)
# ===============================================================
def build_report() -> str:
    today = date.today().isoformat()
    return (f"{SHOP_NAME} - Daily report {today}\n\n"
            f"SALES\n{sales_summary.invoke({'date': today})}\n\n"
            f"PENDING ORDERS\n{pending_orders.invoke({})}\n\n"
            f"LOW STOCK\n{low_stock_report.invoke({})}\n\n"
            f"UDHAAR\n{udhaar_list.invoke({})}")


async def daily_report(context: ContextTypes.DEFAULT_TYPE):
    report = await asyncio.to_thread(build_report)
    if OWNER_CHAT_ID:
        await context.bot.send_message(int(OWNER_CHAT_ID), report)
    await asyncio.to_thread(send_email, f"{SHOP_NAME} - daily report {date.today()}", report)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Unhandled error: %s", context.error)


def main():
    store = get_store()
    log.info("Data store: %s", store.backend)
    if not OWNER_CHAT_ID:
        log.warning("OWNER_CHAT_ID is empty. Send /myid to the bot and put the number in .env.")

    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler(["customermode", "ownermode"], set_mode))
    app.add_handler(CommandHandler(["orders", "stock", "udhaar", "report"], owner_command))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)

    if app.job_queue:
        app.job_queue.run_daily(daily_report, time=time(21, 30, tzinfo=IST))
        log.info("Daily report scheduled at 9:30 PM IST")
    else:
        log.warning("Job queue not installed: pip install \"python-telegram-bot[job-queue]\"")

    log.info("Bot is running. Open Telegram and message your bot. Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
