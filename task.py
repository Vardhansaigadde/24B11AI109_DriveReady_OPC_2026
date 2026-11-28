"""
Day-5: Memory and RAG
Task: (A) RAG - the agent answers shop questions (timings, delivery, returns, offers)
          from the shop's own document instead of guessing.
      (B) Memory - short-term (the conversation) and long-term (the customer's
          name, address, preferences and past orders, saved between runs).

Run:  python Day-5/task.py
"""

import json
import os
import sys
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

from kirana_tools import CUSTOMER_TOOLS, _customer, get_store  # noqa: E402
from knowledge import ShopKnowledge  # noqa: E402

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)

print("Loading shop knowledge...")
knowledge = ShopKnowledge()
print(f"{len(knowledge.chunks)} chunks loaded, using {knowledge.mode}")


# ===============================================================
# RAG TOOL
# ===============================================================
@tool
def search_shop_info(question: str) -> str:
    """Search the shop's information: timings, delivery area and charges, payment, UPI,
    udhaar policy, returns, offers, bulk orders, quality, contact. Use it for any shop question."""
    docs = knowledge.search(question, k=3)
    return "\n\n".join(d.page_content for d in docs)


# ===============================================================
# LONG-TERM MEMORY: a JSON file that survives restarts
# (short-term memory = the checkpointer below)
# ===============================================================
MEMORY_FILE = Path(__file__).parent / "data" / "customer_memory.json"


def load_memory() -> dict:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    return {}


def save_memory(memory: dict):
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")


@tool
def remember_customer(fact: Literal["name", "address", "language", "preference"], value: str,
                      config: RunnableConfig) -> str:
    """Save a fact about the customer for future conversations: their name, delivery address,
    preferred language, or a preference (e.g. 'likes Heritage milk', 'no onions on Tuesdays')."""
    customer_id, _ = _customer(config)
    memory = load_memory()
    profile = memory.setdefault(customer_id, {"preferences": []})
    if fact == "preference":
        if value not in profile["preferences"]:
            profile["preferences"].append(value)
    else:
        profile[fact] = value
    save_memory(memory)
    return f"Saved {fact}: {value}"


@tool
def recall_customer(config: RunnableConfig) -> str:
    """Get what we know about this customer: saved profile and their last orders.
    Call this at the START of a conversation, and when they say 'my usual order'."""
    customer_id, _ = _customer(config)
    profile = load_memory().get(customer_id)
    orders = get_store().customer_orders(customer_id)[-3:]
    if not profile and not orders:
        return "New customer. Nothing saved yet."
    lines = [f"Profile: {json.dumps(profile, ensure_ascii=False)}" if profile else "No saved profile."]
    if orders:
        lines.append("Last orders:")
        lines += [f"- {o['date']} {o['order_id']}: {o['items']} (Rs {o['total']:g}, {o['status']})" for o in orders]
    return "\n".join(lines)


SYSTEM_PROMPT = """You are the WhatsApp assistant of "Sri Lakshmi Kirana Store", Kakinada.

MEMORY
- At the start of every conversation call recall_customer and greet returning customers by name.
- When the customer tells you their name, address, language or a preference, save it with remember_customer.
- For "my usual order" / "same as last time", use their last order from recall_customer.

SHOP QUESTIONS
- For timings, delivery, payment, udhaar, returns, offers or bulk orders: use search_shop_info
  and answer ONLY from what it returns. If it doesn't have the answer, say you will ask the owner.

ORDERS
- Use tools for prices, stock and bills. Never guess a price or do maths yourself.
- Show the bill and get a "yes" before place_order. Use the saved name/address if available.

Reply in the customer's language (English, Telugu or Hindi). Keep replies short and friendly."""

# SHORT-TERM MEMORY: the checkpointer saves the conversation per thread_id,
# so we only send the NEW message each turn (no manual history list like Day-3).
agent = create_agent(
    llm,
    tools=[search_shop_info, remember_customer, recall_customer, *CUSTOMER_TOOLS],
    system_prompt=SYSTEM_PROMPT,
    checkpointer=InMemorySaver(),
)


def rag_demo():
    print("\n" + "=" * 60)
    print("PART A: RAG - which chunks are found for each question")
    print("=" * 60)
    for q in ["Do you deliver to Sarpavaram?", "Can I return opened packets?", "What is your UPI ID?"]:
        docs = knowledge.search(q, k=2)
        print(f"\nQ: {q}")
        for d in docs:
            print(f"   -> [{d.metadata['section']}] {d.page_content[:90]}...")


def chat():
    print("\n" + "=" * 60)
    print("PART B: Chat with memory (type 'exit' to quit)")
    print("=" * 60)
    phone = input("Enter your phone number to log in (try the same number again later): ").strip() or "9999999999"
    config = {"configurable": {"thread_id": phone, "customer_id": phone}}
    print("Try: 'Hi, I'm Priya from Gandhi Nagar', 'do you deliver on Sunday evening?', "
          "'I like Heritage milk', then exit and run again with the same number.")

    turn = "Hi"            # the agent greets first, using recall_customer
    while True:
        result = agent.invoke({"messages": [HumanMessage(turn)]}, config)
        # show the tool calls made in this turn (everything after the last human message)
        msgs = result["messages"]
        last_human = max(i for i, m in enumerate(msgs) if isinstance(m, HumanMessage))
        for msg in msgs[last_human + 1:]:
            if isinstance(msg, AIMessage) and msg.tool_calls:
                for call in msg.tool_calls:
                    print(f"   [tool] {call['name']}({call['args']})")
            elif isinstance(msg, ToolMessage):
                print(f"   [result] {msg.content[:120].replace(chr(10), ' | ')}")
        print(f"Agent: {result['messages'][-1].content}")

        turn = input("\nCustomer: ").strip()
        while not turn:
            turn = input("Customer: ").strip()
        if turn.lower() in {"exit", "quit", "bye"}:
            break

    print("\nLong-term memory saved to data/customer_memory.json:")
    print(json.dumps(load_memory().get(phone, {}), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    rag_demo()
    chat()
