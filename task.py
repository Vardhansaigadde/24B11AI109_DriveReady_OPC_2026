"""
Day-6: Workflows with LangGraph
Task: Build the kirana assistant as a LangGraph WORKFLOW (a fixed graph of steps)
      instead of a free-running agent: understand -> route -> do the work in Python -> reply.

Run:  python Day-6/task.py           -> prints the graph, then chat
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
from pydantic import BaseModel, Field

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

from kirana_tools import OrderItem, compute_bill, create_order, get_store  # noqa: E402
from knowledge import ShopKnowledge  # noqa: E402

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)
knowledge = ShopKnowledge()

Intent = Literal["greeting", "price_or_stock", "add_to_cart", "remove_from_cart", "show_bill",
                 "confirm_order", "shop_info", "udhaar", "complaint", "other"]


# ===============================================================
# 1. STATE: the data that flows through the graph
#    (saved per customer by the checkpointer, so the cart survives between messages)
# ===============================================================
class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]   # chat history (appended, not replaced)
    intent: str
    items: list[dict]
    language: str
    cart: dict[str, float]          # item -> quantity
    customer: dict[str, str]        # name, phone, address
    facts: str                      # results from the Python step, used to write the reply


# Structured output for the "understand" step
class Understanding(BaseModel):
    intent: Intent = Field(description="What the customer wants in THIS message")
    items: list[OrderItem] = Field(default_factory=list, description="Items and quantities mentioned, if any")
    language: str = Field(description="Customer's language: English, Telugu, Hindi or Mixed")
    customer_name: Optional[str] = Field(default=None, description="Name, if the customer gave it")
    phone: Optional[str] = Field(default=None, description="Phone number, if given")
    address: Optional[str] = Field(default=None, description="Delivery address, if given")


# ===============================================================
# 2. NODES: each node is a Python function that takes the state and returns updates
# ===============================================================
def understand(state: State) -> dict:
    """LLM call #1: classify the message and extract items/details (no free text)."""
    last_bot = next((m.content for m in reversed(state["messages"][:-1]) if isinstance(m, AIMessage)), "")
    prompt = (
        "You classify messages for a kirana (grocery) store assistant.\n"
        f"Current cart: {state.get('cart') or 'empty'}\n"
        f"Assistant's previous message: {last_bot or '(none)'}\n"
        f"Customer's new message: {state['messages'][-1].content}\n\n"
        "Rules: 'yes/ok/confirm/place it' after a bill = confirm_order. "
        "Wanting items = add_to_cart. Asking a price or availability only = price_or_stock. "
        "Timings, delivery, payment, returns, offers = shop_info. Credit/baaki balance = udhaar."
    )
    u: Understanding = llm.with_structured_output(Understanding).invoke(prompt)

    customer = dict(state.get("customer") or {})
    for field in ("customer_name", "phone", "address"):
        if getattr(u, field):
            customer[field] = getattr(u, field)
    return {"intent": u.intent, "items": [i.model_dump() for i in u.items],
            "language": u.language, "customer": customer}


def lookup(state: State) -> dict:
    store, lines = get_store(), []
    for it in state.get("items", []):
        row = store.find_item(it["item"])
        if not row:
            lines.append(f"{it['item']}: not sold here")
        else:
            stock = "OUT OF STOCK" if row["stock"] <= 0 else f"{row['stock']:g} {row['unit']} in stock"
            lines.append(f"{row['item']}: Rs {row['price']:g}/{row['unit']}, {stock}")
    return {"facts": "\n".join(lines) or "Ask which item they mean."}


def add_to_cart(state: State) -> dict:
    cart = dict(state.get("cart") or {})
    for it in state.get("items", []):
        row = get_store().find_item(it["item"])
        cart[row["item"] if row else it["item"]] = it["quantity"]
    bill = compute_bill([{"item": k, "quantity": v} for k, v in cart.items()])
    return {"cart": cart, "facts": f"Cart updated. Current bill:\n{bill.text()}\nAsk if they want anything else or to confirm."}


def remove_from_cart(state: State) -> dict:
    cart = dict(state.get("cart") or {})
    for it in state.get("items", []):
        row = get_store().find_item(it["item"])
        cart.pop(row["item"] if row else it["item"], None)
    bill = compute_bill([{"item": k, "quantity": v} for k, v in cart.items()]) if cart else None
    return {"cart": cart, "facts": f"Removed. Bill now:\n{bill.text()}" if bill else "Cart is now empty."}


def show_bill(state: State) -> dict:
    cart = state.get("cart") or {}
    if not cart:
        return {"facts": "Cart is empty. Ask what they would like to order."}
    return {"facts": compute_bill([{"item": k, "quantity": v} for k, v in cart.items()]).text()}


def confirm_order(state: State) -> dict:
    cart, c = state.get("cart") or {}, state.get("customer") or {}
    if not cart:
        return {"facts": "Cart is empty, nothing to confirm."}
    missing = [f for f in ("customer_name", "phone", "address") if not c.get(f)]
    if missing:
        return {"facts": f"Before placing the order, ask the customer for: {', '.join(missing)}"}
    order_id, message = create_order(c["phone"], c["customer_name"], c["phone"], c["address"],
                                     [{"item": k, "quantity": v} for k, v in cart.items()])
    return {"facts": message, "cart": {} if order_id else cart}


def shop_info(state: State) -> dict:
    docs = knowledge.search(state["messages"][-1].content, k=3)
    return {"facts": "Answer ONLY from this shop information:\n" + "\n".join(d.page_content for d in docs)}


def udhaar(state: State) -> dict:
    phone = (state.get("customer") or {}).get("phone")
    if not phone:
        return {"facts": "Ask for their registered phone number to check udhaar."}
    row = get_store().udhaar(phone)
    return {"facts": f"Pending udhaar: Rs {row['balance']:g}" if row else "No pending udhaar (Rs 0)."}


def complaint(state: State) -> dict:
    return {"facts": "Apologise sincerely. Say the owner will call them within 1 hour. "
                     "Ask for the order ID if they have it."}


def small_talk(state: State) -> dict:
    return {"facts": "Greet or help politely. Mention they can order groceries, ask prices, timings or udhaar."}


def respond(state: State) -> dict:
    """LLM call #2: write a short, friendly reply using ONLY the facts."""
    reply = llm.invoke([
        SystemMessage("You are the WhatsApp assistant of Sri Lakshmi Kirana Store, Kakinada. "
                      f"Reply in {state.get('language', 'English')}, in 1-4 short lines. "
                      "Use ONLY the facts given. Never invent prices, totals or policies."),
        HumanMessage(f"Customer said: {state['messages'][-1].content}\n\nFACTS:\n{state.get('facts', '')}"),
    ])
    return {"messages": [AIMessage(reply.content)]}


# ===============================================================
# 3. EDGES: connect the nodes. The router picks the next node from the intent.
# ===============================================================
ROUTES = {
    "price_or_stock": "lookup", "add_to_cart": "add_to_cart", "remove_from_cart": "remove_from_cart",
    "show_bill": "show_bill", "confirm_order": "confirm_order", "shop_info": "shop_info",
    "udhaar": "udhaar", "complaint": "complaint", "greeting": "small_talk", "other": "small_talk",
}


def route(state: State) -> str:
    return ROUTES.get(state.get("intent", "other"), "small_talk")


def build_graph():
    g = StateGraph(State)
    g.add_node("understand", understand)
    for name, fn in [("lookup", lookup), ("add_to_cart", add_to_cart), ("remove_from_cart", remove_from_cart),
                     ("show_bill", show_bill), ("confirm_order", confirm_order), ("shop_info", shop_info),
                     ("udhaar", udhaar), ("complaint", complaint), ("small_talk", small_talk)]:
        g.add_node(name, fn)
        g.add_edge(name, "respond")
    g.add_node("respond", respond)

    g.add_edge(START, "understand")
    g.add_conditional_edges("understand", route, sorted(set(ROUTES.values())))
    g.add_edge("respond", END)
    return g.compile(checkpointer=InMemorySaver())


app = build_graph()


def chat():
    config = {"configurable": {"thread_id": "customer-1"}}
    print("\nChat with the workflow (type 'exit' to quit)")
    print("Try: '2 kg atta and 3 paalu', 'add 1 litre oil', 'remove milk', 'bill please', "
          "'yes confirm. Ravi, 9876543210, 12 Main Road', 'are you open on Sunday?'")
    while True:
        text = input("\nCustomer: ").strip()
        if text.lower() in {"exit", "quit", "bye"}:
            break
        if not text:
            continue
        result = app.invoke({"messages": [HumanMessage(text)]}, config)
        print(f"   [route] {result['intent']} -> {route(result)} | cart: {result.get('cart') or {}}")
        print(f"Agent: {result['messages'][-1].content}")


if __name__ == "__main__":
    mermaid = app.get_graph().draw_mermaid()
    (Path(__file__).parent / "graph.md").write_text(f"```mermaid\n{mermaid}\n```\n", encoding="utf-8")
    print("Workflow graph (also saved to Day-6/graph.md, GitHub draws it as a diagram):\n")
    print(mermaid)
    chat()
