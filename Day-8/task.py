"""
Day-8: An AI workforce with a supervisor
Task: Instead of one agent doing everything, build a TEAM of specialist agents
      and a SUPERVISOR agent that gives each one its part of the job.

  Supervisor (the owner's manager)
   |-- Sales agent      : prices, bills, placing orders for walk-in / phone customers
   |-- Inventory agent  : stock, low-stock alerts, reorder list, message to the distributor
   |-- Accounts agent   : sales summary, pending orders, udhaar, payments
   |-- Support agent    : shop policies (RAG), replies to customer questions/complaints

The shop OWNER talks to the supervisor, e.g.
  "Good morning. Give me today's sales, pending orders and what I need to reorder."

Run:  python Day-8/task.py
"""

import os
import sys
from datetime import date

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

from kirana_tools import (  # noqa: E402
    calculate_bill, check_stock, get_price, list_items, low_stock_report, order_status,
    pending_orders, place_order, record_udhaar, sales_summary, udhaar_list, update_stock,
)
from knowledge import ShopKnowledge  # noqa: E402

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
llm = ChatGroq(model=MODEL, temperature=0)
knowledge = ShopKnowledge()


@tool
def search_shop_info(question: str) -> str:
    """Search the shop's policies: timings, delivery, payment, udhaar policy, returns, offers, bulk orders."""
    return "\n\n".join(d.page_content for d in knowledge.search(question, k=3))


# ===============================================================
# 1. THE WORKERS: each is a small agent with only the tools it needs
#    (fewer tools = fewer mistakes, shorter prompts = lower cost)
# ===============================================================
sales_agent = create_agent(
    llm, tools=[list_items, get_price, check_stock, calculate_bill, place_order, order_status],
    system_prompt="You are the SALES agent of a kirana store. Price items, make bills and place orders "
                  "using tools. Never do maths yourself. Place an order only if the task says it is confirmed "
                  "and gives name, 10-digit phone and address. Return a short factual result.")

inventory_agent = create_agent(
    llm, tools=[list_items, check_stock, low_stock_report, update_stock],
    system_prompt="You are the INVENTORY agent of a kirana store. Report stock, find low-stock items, update "
                  "stock when goods arrive, and when asked, write a short WhatsApp reorder message to the "
                  "distributor (Sai Traders) listing items and quantities. Return a short factual result.")

accounts_agent = create_agent(
    llm, tools=[sales_summary, pending_orders, udhaar_list, record_udhaar],
    system_prompt=f"You are the ACCOUNTS agent of a kirana store. Today is {date.today().isoformat()}. "
                  "Give sales summaries, pending orders and udhaar (credit) lists, and record payments "
                  "(negative amount) or new credit (positive amount). Return a short factual result with numbers.")

support_agent = create_agent(
    llm, tools=[search_shop_info],
    system_prompt="You are the SUPPORT agent of a kirana store. Answer policy questions ONLY from "
                  "search_shop_info, and draft polite replies to customers (English, Telugu or Hindi as asked).")

WORKERS = {"sales": sales_agent, "inventory": inventory_agent,
           "accounts": accounts_agent, "support": support_agent}


def run_worker(name: str, task: str) -> str:
    print(f"   [supervisor -> {name}] {task}")
    result = WORKERS[name].invoke({"messages": [HumanMessage(task)]})
    answer = result["messages"][-1].content
    print(f"   [{name} -> supervisor] {answer[:160].replace(chr(10), ' | ')}{'...' if len(answer) > 160 else ''}")
    return answer


# ===============================================================
# 2. THE WORKERS AS TOOLS: the supervisor "calls" a worker like a tool
# ===============================================================
@tool
def ask_sales(task: str) -> str:
    """Give a task to the SALES agent: prices, bills, placing or checking customer orders.
    Write the full task with all details (items, quantities, customer name/phone/address)."""
    return run_worker("sales", task)


@tool
def ask_inventory(task: str) -> str:
    """Give a task to the INVENTORY agent: stock levels, low stock, updating stock, reorder message for the distributor."""
    return run_worker("inventory", task)


@tool
def ask_accounts(task: str) -> str:
    """Give a task to the ACCOUNTS agent: sales summary, pending orders, udhaar list, recording payments or credit."""
    return run_worker("accounts", task)


@tool
def ask_support(task: str) -> str:
    """Give a task to the SUPPORT agent: shop policy questions, or drafting a reply to a customer."""
    return run_worker("support", task)


# ===============================================================
# 3. THE SUPERVISOR: plans, delegates, combines
# ===============================================================
supervisor = create_agent(
    llm,
    tools=[ask_sales, ask_inventory, ask_accounts, ask_support],
    system_prompt="""You are the SUPERVISOR: the AI manager of Sri Lakshmi Kirana Store.
You talk to the shop OWNER (Lakshmi Narayana garu). You do NOT have shop data yourself.
1. Break the owner's request into parts.
2. Give each part to the right worker (sales, inventory, accounts, support). Several workers can be used.
3. Give each worker a complete, self-contained task (they can't see this chat).
4. Combine the answers into one short, clear report for the owner with the key numbers and next actions.
Never make up numbers; use only what the workers return.""",
    checkpointer=InMemorySaver(),
)


def chat():
    config = {"configurable": {"thread_id": "owner"}}
    print("You are the SHOP OWNER talking to your AI manager (type 'exit' to quit). Try:")
    print("  - Good morning! Give me today's sales, pending orders and what I need to reorder.")
    print("  - Ravi (9876543210) paid 500 rupees of his udhaar. Also how much does everyone owe in total?")
    print("  - Sugar 50 kg arrived. Update stock and write the reorder message for the rest.")
    print("  - A customer asks in Telugu if we deliver to Sarpavaram and the charges. Draft my reply.")
    while True:
        text = input("\nOwner: ").strip()
        if text.lower() in {"exit", "quit", "bye"}:
            break
        if not text:
            continue
        result = supervisor.invoke({"messages": [HumanMessage(text)]}, config)
        print(f"\nAI Manager: {result['messages'][-1].content}")


if __name__ == "__main__":
    chat()
