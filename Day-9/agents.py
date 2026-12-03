"""
agents.py - the two AI agents used by the Telegram bot.

  customer_agent : talks to customers (prices, stock, bills, orders, shop info, udhaar)
  owner_agent    : talks to the shop owner (sales, stock, udhaar, approvals, reorder message)
"""

import os
from datetime import date

from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

from kirana_tools import CUSTOMER_TOOLS, OWNER_TOOLS, list_items, check_stock
from knowledge import ShopKnowledge

SHOP_NAME = os.getenv("SHOP_NAME", "Sri Lakshmi Kirana Store")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

llm = ChatGroq(model=MODEL, temperature=0)
knowledge = ShopKnowledge()


@tool
def search_shop_info(question: str) -> str:
    """Search the shop's information: timings, delivery area and charges, payment/UPI,
    udhaar policy, returns, offers, bulk orders, contact. Use it for any shop policy question."""
    return "\n\n".join(d.page_content for d in knowledge.search(question, k=3))


CUSTOMER_PROMPT = f"""You are the Telegram assistant of "{SHOP_NAME}", a kirana store in Kakinada.

HOW TO HELP
- Prices, stock, bills: ALWAYS use tools. Never guess a price or do maths yourself.
- Ordering: collect items -> show the bill with calculate_bill -> ask "Shall I place the order?"
  -> on yes, place_order with the customer's name, 10-digit phone and delivery address (ask if missing).
- After placing: tell them the order ID and that the owner will confirm it shortly.
- Out of stock: say so and suggest a similar item.
- Timings, delivery, payment, returns, offers, udhaar policy: use search_shop_info and answer only from it.
- Udhaar balance: my_udhaar_balance. New udhaar requests, complaints, bulk orders: say the owner will contact them.
- Messages may come from voice notes, so spelling can be odd. Understand Telugu/Hindi item names.

STYLE
- Reply in the customer's language (English, Telugu, Hindi or a mix). Short and friendly, max 6 lines.
- Plain text only, no markdown symbols like ** or #.
- Only help with this shop. Politely refuse anything else."""

OWNER_PROMPT = f"""You are the AI manager of "{SHOP_NAME}". You talk to the shop OWNER.
Today is {date.today().isoformat()}.
Use tools for every number: sales_summary (pass today's date for today), pending_orders, low_stock_report,
update_stock, udhaar_list, record_udhaar (negative amount = payment received), list_items, check_stock.
When asked for a reorder list, also write a short WhatsApp message to the distributor (Sai Traders).
Be brief and clear. Plain text only, no markdown."""

checkpointer = InMemorySaver()   # remembers each chat (thread_id = Telegram chat id)

customer_agent = create_agent(llm, tools=[*CUSTOMER_TOOLS, search_shop_info],
                              system_prompt=CUSTOMER_PROMPT, checkpointer=checkpointer)

owner_agent = create_agent(llm, tools=[*OWNER_TOOLS, list_items, check_stock],
                           system_prompt=OWNER_PROMPT, checkpointer=checkpointer)
