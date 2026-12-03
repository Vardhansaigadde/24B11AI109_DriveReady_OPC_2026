"""
Day-7: Hand-offs and owner approval (human-in-the-loop)
Task: Extend the Day-6 workflow so the AI PAUSES and asks the shop owner when a
      decision is risky, and HANDS OFF the chat to the owner when a human is needed.

Rules:
  - Orders up to Rs 1000 paid by cash/UPI      -> confirmed automatically
  - Orders above Rs 1000, or on udhaar (credit) -> owner must approve
  - Complaints, bulk orders, "talk to owner"    -> handed off to the owner

Run:  python Day-7/task.py      (you play both the customer and the owner)
"""

import os
import sys
from pathlib import Path
from typing import Annotated, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

from kirana_tools import OrderItem, compute_bill, create_order, get_store  # noqa: E402
from knowledge import ShopKnowledge  # noqa: E402

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)
knowledge = ShopKnowledge()

APPROVAL_LIMIT = 1000      # orders above this need the owner
UDHAAR_LIMIT = 2000        # max credit per customer (from shop policy)

Intent = Literal["greeting", "price_or_stock", "add_to_cart", "remove_from_cart", "show_bill",
                 "confirm_order", "shop_info", "udhaar", "complaint", "talk_to_owner", "other"]


class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    intent: str
    items: list[dict]
    language: str
    payment: str
    cart: dict[str, float]
    customer: dict[str, str]
    facts: str
    approval_reason: str        # set when the order needs the owner


class Understanding(BaseModel):
    intent: Intent = Field(description="What the customer wants in THIS message")
    items: list[OrderItem] = Field(default_factory=list, description="Items and quantities mentioned")
    language: str = Field(description="Customer's language: English, Telugu, Hindi or Mixed")
    payment: Optional[Literal["cash", "upi", "udhaar"]] = Field(
        default=None, description="How they will pay, if mentioned. 'write in my account / pay later / baaki' = udhaar")
    customer_name: Optional[str] = Field(default=None)
    phone: Optional[str] = Field(default=None)
    address: Optional[str] = Field(default=None)


# ===============================================================
# NODES (same as Day-6, plus approval and hand-off)
# ===============================================================
def understand(state: State) -> dict:
    last_bot = next((m.content for m in reversed(state["messages"][:-1]) if isinstance(m, AIMessage)), "")
    prompt = (
        "You classify messages for a kirana (grocery) store assistant.\n"
        f"Current cart: {state.get('cart') or 'empty'}\n"
        f"Assistant's previous message: {last_bot or '(none)'}\n"
        f"Customer's new message: {state['messages'][-1].content}\n\n"
        "Rules: 'yes/ok/confirm/place it' after a bill = confirm_order. Wanting items = add_to_cart. "
        "Only asking price/availability = price_or_stock. Timings, delivery, payment, returns, offers = shop_info. "
        "Checking credit balance = udhaar. Damaged/wrong/late items = complaint. "
        "Wanting the owner, a bulk/function order or a special discount = talk_to_owner."
    )
    u: Understanding = llm.with_structured_output(Understanding).invoke(prompt)
    customer = dict(state.get("customer") or {})
    for field in ("customer_name", "phone", "address"):
        if getattr(u, field):
            customer[field] = getattr(u, field)
    return {"intent": u.intent, "items": [i.model_dump() for i in u.items], "language": u.language,
            "customer": customer, "payment": u.payment or state.get("payment") or "cash",
            "approval_reason": ""}


def lookup(state: State) -> dict:
    lines = []
    for it in state.get("items", []):
        row = get_store().find_item(it["item"])
        if not row:
            lines.append(f"{it['item']}: not sold here")
        else:
            stock = "OUT OF STOCK" if row["stock"] <= 0 else f"{row['stock']:g} {row['unit']} in stock"
            lines.append(f"{row['item']}: Rs {row['price']:g}/{row['unit']}, {stock}")
    return {"facts": "\n".join(lines) or "Ask which item they mean."}


def _cart_items(cart: dict) -> list[dict]:
    return [{"item": k, "quantity": v} for k, v in cart.items()]


def add_to_cart(state: State) -> dict:
    cart = dict(state.get("cart") or {})
    for it in state.get("items", []):
        row = get_store().find_item(it["item"])
        cart[row["item"] if row else it["item"]] = it["quantity"]
    return {"cart": cart, "facts": f"Cart updated. Bill:\n{compute_bill(_cart_items(cart)).text()}\n"
                                   "Ask if they want anything else or to confirm."}


def remove_from_cart(state: State) -> dict:
    cart = dict(state.get("cart") or {})
    for it in state.get("items", []):
        row = get_store().find_item(it["item"])
        cart.pop(row["item"] if row else it["item"], None)
    return {"cart": cart, "facts": f"Removed. Bill now:\n{compute_bill(_cart_items(cart)).text()}"
            if cart else "Cart is now empty."}


def show_bill(state: State) -> dict:
    cart = state.get("cart") or {}
    return {"facts": compute_bill(_cart_items(cart)).text() if cart else "Cart is empty."}


def confirm_order(state: State) -> dict:
    """Check details, then either place the order or send it for owner approval."""
    cart, c = state.get("cart") or {}, state.get("customer") or {}
    if not cart:
        return {"facts": "Cart is empty, nothing to confirm."}
    missing = [f for f in ("customer_name", "phone", "address") if not c.get(f)]
    if missing:
        return {"facts": f"Before placing the order, ask the customer for: {', '.join(missing)}"}

    bill = compute_bill(_cart_items(cart))
    reasons = []
    if bill.total > APPROVAL_LIMIT:
        reasons.append(f"order total Rs {bill.total:g} is above Rs {APPROVAL_LIMIT}")
    if state.get("payment") == "udhaar":
        reasons.append("customer wants udhaar (credit)")
    if reasons:
        return {"approval_reason": " and ".join(reasons)}       # -> owner_approval node

    order_id, message = create_order(c["phone"], c["customer_name"], c["phone"], c["address"],
                                     _cart_items(cart), status="CONFIRMED")
    return {"facts": message, "cart": {} if order_id else cart}


def owner_approval(state: State) -> dict:
    """HUMAN-IN-THE-LOOP: interrupt() pauses the graph and saves its state.
    It continues only when the owner answers with Command(resume=...)."""
    c, cart = state["customer"], state["cart"]
    bill = compute_bill(_cart_items(cart))
    current_udhaar = (get_store().udhaar(c["phone"]) or {}).get("balance", 0)

    decision = interrupt({
        "type": "approval",
        "reason": state["approval_reason"],
        "customer": f"{c['customer_name']} ({c['phone']}), {c['address']}",
        "payment": state.get("payment"),
        "bill": bill.text(),
        "current_udhaar": current_udhaar,
        "udhaar_after": current_udhaar + bill.total if state.get("payment") == "udhaar" else None,
        "udhaar_limit": UDHAAR_LIMIT,
    })
    # ---- code below runs only after the owner answers ----
    if not decision.get("approved"):
        return {"facts": f"The owner could not approve this order. Owner's note: {decision.get('note') or 'none'}. "
                         "Apologise and offer to change the order or pay by cash/UPI."}

    order_id, message = create_order(c["phone"], c["customer_name"], c["phone"], c["address"],
                                     _cart_items(cart), status="APPROVED")
    if order_id and state.get("payment") == "udhaar":
        balance = get_store().change_udhaar(c["phone"], c["customer_name"], bill.total)
        message += f"\nAdded to udhaar. New udhaar balance: Rs {balance:g}"
    note = f"\nOwner's note: {decision['note']}" if decision.get("note") else ""
    return {"facts": f"The owner APPROVED the order.\n{message}{note}", "cart": {} if order_id else cart}


def handoff(state: State) -> dict:
    """Hand the conversation to the owner. The owner's reply goes to the customer as-is."""
    recent = "\n".join(f"{'Customer' if isinstance(m, HumanMessage) else 'Bot'}: {m.content}"
                       for m in state["messages"][-6:])
    owner_reply = interrupt({
        "type": "handoff",
        "why": state.get("intent"),
        "customer": state.get("customer") or {},
        "conversation": recent,
    })
    return {"messages": [AIMessage(f"[Owner] {owner_reply}")]}


def shop_info(state: State) -> dict:
    docs = knowledge.search(state["messages"][-1].content, k=3)
    return {"facts": "Answer ONLY from this shop information:\n" + "\n".join(d.page_content for d in docs)}


def udhaar(state: State) -> dict:
    phone = (state.get("customer") or {}).get("phone")
    if not phone:
        return {"facts": "Ask for their registered phone number to check udhaar."}
    row = get_store().udhaar(phone)
    return {"facts": f"Pending udhaar: Rs {row['balance']:g} (limit Rs {UDHAAR_LIMIT})" if row else "No pending udhaar."}


def small_talk(state: State) -> dict:
    return {"facts": "Greet or help politely. They can order groceries, ask prices, timings or udhaar."}


def respond(state: State) -> dict:
    reply = llm.invoke([
        SystemMessage("You are the WhatsApp assistant of Sri Lakshmi Kirana Store, Kakinada. "
                      f"Reply in {state.get('language', 'English')}, in 1-4 short lines. "
                      "Use ONLY the facts given. Never invent prices, totals or policies."),
        HumanMessage(f"Customer said: {state['messages'][-1].content}\n\nFACTS:\n{state.get('facts', '')}"),
    ])
    return {"messages": [AIMessage(reply.content)]}


# ===============================================================
# GRAPH
# ===============================================================
ROUTES = {
    "price_or_stock": "lookup", "add_to_cart": "add_to_cart", "remove_from_cart": "remove_from_cart",
    "show_bill": "show_bill", "confirm_order": "confirm_order", "shop_info": "shop_info",
    "udhaar": "udhaar", "complaint": "handoff", "talk_to_owner": "handoff",
    "greeting": "small_talk", "other": "small_talk",
}


def route(state: State) -> str:
    return ROUTES.get(state.get("intent", "other"), "small_talk")


def after_confirm(state: State) -> str:
    return "owner_approval" if state.get("approval_reason") else "respond"


def build_graph():
    g = StateGraph(State)
    g.add_node("understand", understand)
    for name, fn in [("lookup", lookup), ("add_to_cart", add_to_cart), ("remove_from_cart", remove_from_cart),
                     ("show_bill", show_bill), ("shop_info", shop_info), ("udhaar", udhaar),
                     ("small_talk", small_talk), ("owner_approval", owner_approval)]:
        g.add_node(name, fn)
        g.add_edge(name, "respond")
    g.add_node("confirm_order", confirm_order)
    g.add_node("handoff", handoff)
    g.add_node("respond", respond)

    g.add_edge(START, "understand")
    g.add_conditional_edges("understand", route, sorted(set(ROUTES.values())))
    g.add_conditional_edges("confirm_order", after_confirm, ["owner_approval", "respond"])
    g.add_edge("handoff", END)               # the owner's own words go straight to the customer
    g.add_edge("respond", END)
    return g.compile(checkpointer=InMemorySaver())   # interrupts NEED a checkpointer


app = build_graph()


# ===============================================================
# CONSOLE: you play the customer AND the owner
# ===============================================================
def ask_owner(payload: dict):
    print("\n" + "-" * 20 + " OWNER'S PHONE " + "-" * 20)
    if payload["type"] == "approval":
        print(f"APPROVAL NEEDED: {payload['reason']}")
        print(f"Customer: {payload['customer']} | Payment: {payload['payment']}")
        print(payload["bill"])
        if payload["udhaar_after"] is not None:
            flag = "  (!) ABOVE LIMIT" if payload["udhaar_after"] > payload["udhaar_limit"] else ""
            print(f"Udhaar now Rs {payload['current_udhaar']:g} -> after this order "
                  f"Rs {payload['udhaar_after']:g} (limit Rs {payload['udhaar_limit']}){flag}")
        answer = input("Approve? (y/n): ").strip().lower()
        note = input("Note for the customer (optional): ").strip()
        print("-" * 55)
        return {"approved": answer.startswith("y"), "note": note}

    print(f"HAND-OFF ({payload['why']}). Customer: {payload['customer'] or 'unknown'}")
    print("Recent chat:\n" + payload["conversation"])
    reply = input("Your reply to the customer: ").strip() or "I will call you shortly."
    print("-" * 55)
    return reply


def chat():
    config = {"configurable": {"thread_id": "customer-1"}}
    print("Chat (type 'exit' to quit). Try:")
    print("  1) '10 kg rice, 5 litre oil and 2 kg dal'  -> 'yes. Ravi, 9876543210, 12 Main Road' (above Rs 1000)")
    print("  2) '2 kg atta, write it in my account'     -> confirm (udhaar needs approval)")
    print("  3) 'the milk you sent yesterday was spoiled' (hand-off to owner)")
    while True:
        text = input("\nCustomer: ").strip()
        if text.lower() in {"exit", "quit", "bye"}:
            break
        if not text:
            continue
        result = app.invoke({"messages": [HumanMessage(text)]}, config)
        while "__interrupt__" in result:                       # the graph is paused, waiting for the owner
            owner_answer = ask_owner(result["__interrupt__"][0].value)
            result = app.invoke(Command(resume=owner_answer), config)
        print(f"   [route] {result.get('intent')} | cart: {result.get('cart') or {}}")
        print(f"Agent: {result['messages'][-1].content}")


if __name__ == "__main__":
    mermaid = app.get_graph().draw_mermaid()
    (Path(__file__).parent / "graph.md").write_text(f"```mermaid\n{mermaid}\n```\n", encoding="utf-8")
    chat()
