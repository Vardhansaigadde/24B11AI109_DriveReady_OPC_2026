"""
Day-4: Tools, Pydantic and Google Sheets
Task: Give the kirana agent real tools that read/write a Google Sheet,
      and use Pydantic to validate every order before it is saved.

Run:  python Day-4/task.py           -> demo + chat with the agent
      python Day-4/task.py --chat    -> skip the demo, only chat
"""

import os
import sys

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field, ValidationError

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

from kirana_tools import CUSTOMER_TOOLS, OrderItem, OrderRequest, compute_bill, get_store  # noqa: E402

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)


# ===============================================================
# PART A: Connect to Google Sheets (or local CSV fallback)
# ===============================================================
def part_a_sheets():
    print("=" * 60)
    print("PART A: Shop data")
    print("=" * 60)
    store = get_store()
    print(f"Data is stored in: {store.backend}")
    print(f"Inventory has {len(store.inventory())} items. Low stock: "
          f"{', '.join(r['item'] for r in store.low_stock()) or 'none'}")


# ===============================================================
# PART B: Pydantic - validation and structured output
# ===============================================================
class ParsedOrder(BaseModel):
    """A customer's order message turned into structured data."""
    items: list[OrderItem] = Field(description="Items the customer wants")
    language: str = Field(description="Language of the message: English, Telugu, Hindi or Mixed")


def part_b_pydantic():
    print("\n" + "=" * 60)
    print("PART B: Pydantic")
    print("=" * 60)

    # 1. Validation: bad data is rejected with clear errors
    try:
        OrderRequest(customer_name="R", phone="12345", address="Kakinada",
                     items=[{"item": "atta", "quantity": -2}])
    except ValidationError as e:
        print("Invalid order rejected by Pydantic:")
        for err in e.errors():
            print(f"  - {'.'.join(map(str, err['loc']))}: {err['msg']}")

    good = OrderRequest(customer_name="Ravi", phone="+91 98765 43210", address="Main Road, Kakinada",
                        items=[{"item": "atta", "quantity": 2}])
    print(f"Valid order accepted. Phone cleaned to: {good.phone}")

    # 2. Structured output: the LLM fills a Pydantic model instead of free text
    parser = llm.with_structured_output(ParsedOrder)
    message = "anna 2 kg biyyam, 1 litre nune, 6 guddu kavali"     # Telugu-English mix
    parsed: ParsedOrder = parser.invoke(f"Extract the grocery order from this message: {message}")
    print(f"\nMessage : {message}")
    print(f"Parsed  : {parsed.model_dump()}")
    print("Bill    :\n" + compute_bill(parsed.items).text())


# ===============================================================
# PART C: The agent with Sheet-backed tools
# ===============================================================
SYSTEM_PROMPT = """You are the WhatsApp assistant of "Sri Lakshmi Kirana Store", Kakinada.
- ALWAYS use tools for prices, stock and bills. Never guess a price or do maths yourself.
- Before placing an order: show the bill (calculate_bill) and ask the customer to confirm.
- To place an order you need the customer's name, 10-digit phone number and address. Ask for anything missing.
- If an item is out of stock, say so and suggest a similar item.
- Reply in the customer's language (English, Telugu or Hindi). Keep replies short and friendly.
- Only help with shop-related questions."""


def part_c_chat():
    agent = create_agent(llm, tools=CUSTOMER_TOOLS, system_prompt=SYSTEM_PROMPT)
    print("\n" + "=" * 60)
    print("PART C: Chat with the kirana agent (type 'exit' to quit)")
    print("=" * 60)
    print("Try: 'what do you sell?', 'I want 2 kg atta and 3 paalu packets', then confirm the order.")

    history = []
    while True:
        text = input("\nCustomer: ").strip()
        if text.lower() in {"exit", "quit", "bye"}:
            break
        if not text:
            continue
        history.append(HumanMessage(text))
        result = agent.invoke({"messages": history})
        for msg in result["messages"][len(history):]:
            if isinstance(msg, AIMessage) and msg.tool_calls:
                for call in msg.tool_calls:
                    print(f"   [tool] {call['name']}({call['args']})")
            elif isinstance(msg, ToolMessage):
                print(f"   [result] {msg.content[:150].replace(chr(10), ' | ')}")
        history = result["messages"]
        print(f"Agent: {history[-1].content}")

    print(f"\nOrders saved so far: {len(get_store().orders())} (see the Orders tab in your sheet)")


if __name__ == "__main__":
    part_a_sheets()
    if "--chat" not in sys.argv:
        part_b_pydantic()
    part_c_chat()
