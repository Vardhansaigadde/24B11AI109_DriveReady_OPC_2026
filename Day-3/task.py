"""
Day-3: Chat history and your first AI agent
Task: (A) Show why an LLM needs chat history to remember things.
      (B) Build an AI agent that uses tools and remembers the conversation.

Run:  python Day-3/task.py          -> history demo, then chat with the kirana agent
"""

import os
import sys

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)


# ===============================================================
# PART A: Why history matters
# An LLM API is stateless: it forgets everything between calls.
# To "remember", we send the earlier messages again with every call.
# ===============================================================
def history_demo():
    print("=" * 60)
    print("PART A: Without history vs with history")
    print("=" * 60)

    # Without history: two separate calls
    llm.invoke("Hi, my name is Ravi and I own a kirana store in Kakinada.")
    reply = llm.invoke("What is my name and where is my store?")
    print("\nWITHOUT history ->", reply.content)

    # With history: keep a list of messages and send the whole list each time
    history = [
        SystemMessage("You are a friendly assistant. Answer in one sentence."),
        HumanMessage("Hi, my name is Ravi and I own a kirana store in Kakinada."),
    ]
    history.append(llm.invoke(history))                      # save the AI's reply
    history.append(HumanMessage("What is my name and where is my store?"))
    reply = llm.invoke(history)
    print("WITH history    ->", reply.content)


# ===============================================================
# PART B: The kirana AI agent
# An AGENT = LLM + tools + a loop. The LLM decides WHICH tool to call,
# LangChain runs the Python function, the result goes back to the LLM,
# and it repeats until it can answer the customer.
# ===============================================================

# Shop data (on Day-4 this will move to Google Sheets)
INVENTORY = {
    # item: price (Rs), unit, stock
    "atta":          {"price": 55,  "unit": "kg",     "stock": 40},
    "rice":          {"price": 60,  "unit": "kg",     "stock": 100},
    "sugar":         {"price": 45,  "unit": "kg",     "stock": 0},
    "toor dal":      {"price": 140, "unit": "kg",     "stock": 15},
    "milk":          {"price": 30,  "unit": "packet", "stock": 25},
    "sunflower oil": {"price": 150, "unit": "litre",  "stock": 10},
    "eggs":          {"price": 7,   "unit": "piece",  "stock": 120},
    "bread":         {"price": 40,  "unit": "packet", "stock": 8},
    "surf excel":    {"price": 120, "unit": "packet", "stock": 5},
}


def find_item(name: str):
    """Match a name loosely: 'Atta ', 'atta flour' -> 'atta'."""
    name = name.strip().lower()
    if name in INVENTORY:
        return name
    for item in INVENTORY:
        if item in name or name in item:
            return item
    return None


# The @tool decorator turns a Python function into a tool the LLM can call.
# The docstring is IMPORTANT: the LLM reads it to decide when to use the tool.
@tool
def get_price(item: str) -> str:
    """Get the price of one grocery item in the shop."""
    key = find_item(item)
    if not key:
        return f"'{item}' is not sold in this shop."
    info = INVENTORY[key]
    return f"{key}: Rs {info['price']} per {info['unit']}"


@tool
def check_stock(item: str) -> str:
    """Check whether a grocery item is in stock and how much is available."""
    key = find_item(item)
    if not key:
        return f"'{item}' is not sold in this shop."
    info = INVENTORY[key]
    if info["stock"] == 0:
        return f"{key} is OUT OF STOCK."
    return f"{key}: {info['stock']} {info['unit']} available."


@tool
def calculate_bill(items: dict[str, float]) -> str:
    """Calculate the total bill. Input: item name -> quantity in the item's unit,
    for example {"atta": 2, "milk": 3}."""
    lines, total = [], 0.0
    for name, qty in items.items():
        key = find_item(name)
        if not key:
            lines.append(f"{name}: not sold here")
            continue
        info = INVENTORY[key]
        if qty > info["stock"]:
            lines.append(f"{key}: only {info['stock']} {info['unit']} in stock")
            continue
        amount = info["price"] * qty
        total += amount
        lines.append(f"{key} {qty:g} {info['unit']} x Rs {info['price']} = Rs {amount:.2f}")
    delivery = 0 if total >= 300 else 20
    lines.append(f"Delivery: Rs {delivery} (free above Rs 300)")
    lines.append(f"TOTAL: Rs {total + delivery:.2f}")
    return "\n".join(lines)


SYSTEM_PROMPT = """You are the WhatsApp assistant of "Sri Lakshmi Kirana Store".
- ALWAYS use the tools for prices, stock and bills. Never guess a price or do maths yourself.
- If an item is out of stock, say so and suggest a similar item if one exists.
- Reply in the customer's language (English, Telugu or Hindi). Keep replies short and friendly.
- When the customer confirms the order, show the final bill and say it will be delivered within 30 minutes.
- Only help with shop-related questions."""

agent = create_agent(llm, tools=[get_price, check_stock, calculate_bill], system_prompt=SYSTEM_PROMPT)


def chat_with_agent():
    print("\n" + "=" * 60)
    print("PART B: Kirana AI agent (type 'exit' to quit)")
    print("=" * 60)
    print("Try: 'Is sugar available?', 'Price of toor dal?', "
          "'I want 2 kg atta and 3 milk packets, what is the total?'")

    history = []   # the agent's memory of this conversation
    while True:
        user_text = input("\nCustomer: ").strip()
        if user_text.lower() in {"exit", "quit", "bye"}:
            print("Agent: Thank you for shopping with us!")
            break
        if not user_text:
            continue

        history.append(HumanMessage(user_text))
        result = agent.invoke({"messages": history})
        new_messages = result["messages"][len(history):]
        history = result["messages"]                 # save everything, including tool calls

        # Show which tools the agent used (useful for learning and debugging)
        for msg in new_messages:
            if isinstance(msg, AIMessage) and msg.tool_calls:
                for call in msg.tool_calls:
                    print(f"   [tool call] {call['name']}({call['args']})")
            elif isinstance(msg, ToolMessage):
                print(f"   [tool result] {msg.content.replace(chr(10), ' | ')}")

        print(f"Agent: {history[-1].content}")


if __name__ == "__main__":
    history_demo()
    chat_with_agent()
