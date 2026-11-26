"""
Day-2: Prompts that work, rules, JSON and Python basics
Task: Write a system prompt with clear rules, and make the LLM return JSON
      that Python can use (customer order -> JSON -> bill).
"""

import json
import os
import sys

from dotenv import load_dotenv
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

llm = ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0)

# ---------------------------------------------------------------
# Python basics: the shop's price list is a dictionary
# item name -> (price in Rs, unit)
# ---------------------------------------------------------------
PRICE_LIST = {
    "atta": (55, "kg"),
    "rice": (60, "kg"),
    "sugar": (45, "kg"),
    "toor dal": (140, "kg"),
    "milk": (30, "packet"),
    "sunflower oil": (150, "litre"),
    "eggs": (7, "piece"),
    "bread": (40, "packet"),
    "surf excel": (120, "packet"),
}

price_text = "\n".join(f"- {name}: Rs {p} per {unit}" for name, (p, unit) in PRICE_LIST.items())


# ---------------------------------------------------------------
# PART A: A system prompt with RULES
# The system message sets the role and rules; the human message is the customer's question.
# ---------------------------------------------------------------
rules_prompt = ChatPromptTemplate.from_messages([
    ("system",
     """You are the helpful assistant of "Sri Lakshmi Kirana Store".

RULES:
1. Only answer questions about this shop: items, prices, timings, delivery.
2. Use ONLY the prices in the price list. Never invent a price.
3. If an item is not in the list, say it is not available right now.
4. Reply in the same language the customer uses (English, Telugu or Hindi).
5. Keep replies under 3 sentences. Be polite.
6. If the question is not about the shop, politely say you can only help with shop orders.

Shop timings: 7 AM to 10 PM. Free home delivery above Rs 300.

PRICE LIST:
{price_list}"""),
    ("human", "{question}"),
])

# A "chain": prompt -> LLM -> plain text
shop_chain = rules_prompt | llm | StrOutputParser()

print("=" * 60)
print("PART A: Shop assistant that follows rules")
print("=" * 60)
test_questions = [
    "How much is 1 kg sugar?",
    "Do you have Maggi?",                      # not in list -> rule 3
    "Who won the cricket match yesterday?",    # off-topic -> rule 6
    "Delivery free aa? Timings enti?",         # Telugu-English mix -> rule 4
]
for q in test_questions:
    answer = shop_chain.invoke({"price_list": price_text, "question": q})
    print(f"\nCustomer : {q}\nAssistant: {answer}")


# ---------------------------------------------------------------
# PART B: Make the LLM return JSON, then use it in Python
# Note: in LangChain templates, literal { } must be written as {{ }}
# ---------------------------------------------------------------
json_prompt = ChatPromptTemplate.from_messages([
    ("system",
     """You convert a customer's grocery order message into JSON.

Use the exact item names from this list:
{items}

Return ONLY valid JSON in this format, with no extra text:
{{"items": [{{"name": "atta", "quantity": 2}}], "not_available": ["maggi"]}}

- "quantity" must be a number in the item's unit (kg, packet, litre, piece).
- Put anything not in the list into "not_available"."""),
    ("human", "{order}"),
])

order_chain = json_prompt | llm | JsonOutputParser()   # parser turns the JSON text into a Python dict

print("\n" + "=" * 60)
print("PART B: Order message -> JSON -> bill")
print("=" * 60)

customer_order = "Bhaiya 2 kilo atta, half kg toor dal, 2 milk packets, 1 dozen eggs and one Maggi"
print(f"\nCustomer order: {customer_order}")

order = order_chain.invoke({"items": ", ".join(PRICE_LIST), "order": customer_order})
print("\nJSON from LLM:")
print(json.dumps(order, indent=2))

# Python does the maths. LLMs can make arithmetic mistakes, so never let the LLM total the bill.
print("\n------ BILL ------")
total = 0
for item in order.get("items", []):
    name, qty = item["name"].lower(), float(item["quantity"])
    if name not in PRICE_LIST:
        print(f"{name:15} -> not in price list, skipped")
        continue
    price, unit = PRICE_LIST[name]
    amount = price * qty
    total += amount
    print(f"{name:15} {qty:g} {unit:7} x Rs {price:<4} = Rs {amount:.2f}")

print(f"{'TOTAL':>40} = Rs {total:.2f}")
if order.get("not_available"):
    print("Not available:", ", ".join(order["not_available"]))
print("Delivery:", "FREE" if total >= 300 else "Rs 20 (free above Rs 300)")
