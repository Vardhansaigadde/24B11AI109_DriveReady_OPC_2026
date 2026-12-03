# Day-8: An AI workforce with a supervisor

## Task
Build a **team of specialist agents** managed by a **supervisor agent**: a small "AI staff"
for a One Person Company.

## The idea
A kirana owner does everything alone: sales, stock, accounts, customer questions.
Here each job gets its own AI worker, and a supervisor acts like a manager the owner talks to.

```mermaid
graph TD
    Owner([Shop owner]) <--> S[Supervisor agent<br/>plans and delegates]
    S --> Sales[Sales agent<br/>prices, bills, orders]
    S --> Inv[Inventory agent<br/>stock, reorder list,<br/>distributor message]
    S --> Acc[Accounts agent<br/>sales summary, pending orders,<br/>udhaar, payments]
    S --> Sup[Support agent<br/>shop policies via RAG,<br/>customer replies]
    Sales --- Sheet[(Google Sheet)]
    Inv --- Sheet
    Acc --- Sheet
    Sup --- Docs[(shop_info.md)]
```

## How it works
1. Each **worker** is its own `create_agent(...)` with **only the tools it needs**:
   | Worker | Tools |
   |---|---|
   | Sales | `list_items`, `get_price`, `check_stock`, `calculate_bill`, `place_order`, `order_status` |
   | Inventory | `list_items`, `check_stock`, `low_stock_report`, `update_stock` |
   | Accounts | `sales_summary`, `pending_orders`, `udhaar_list`, `record_udhaar` |
   | Support | `search_shop_info` (RAG from Day-5) |
2. Each worker is wrapped as a **tool** (`ask_sales`, `ask_inventory`, ...) for the supervisor.
   This is the *agents-as-tools* supervisor pattern.
3. The **supervisor** splits the owner's request, calls one or more workers with complete tasks,
   and combines the results into one report. It has a checkpointer, so it remembers the conversation.

**Why not one big agent?** Fewer tools per agent means it picks the right tool more often,
prompts are shorter (cheaper), and each worker can be tested and improved on its own.

## How to run
```bash
python Day-8/task.py
```

## Sample run
```
Owner: Good morning! Give me today's sales, pending orders and what I need to reorder.
   [supervisor -> accounts] Give today's (2026-12-01) sales summary and the list of pending orders.
   [accounts -> supervisor] Orders: 6 | CONFIRMED: 4 orders, Rs 1240 | PENDING: 2 orders, Rs 1890 ...
   [supervisor -> inventory] List low-stock items and write a WhatsApp reorder message to Sai Traders.
   [inventory -> supervisor] sugar 0 kg, tomatoes 3 kg ... Message: "Namaste Sai Traders, please send ..."

AI Manager: Good morning, Lakshmi Narayana garu!
- Sales today: 4 confirmed orders worth Rs 1240.
- 2 orders (Rs 1890) are waiting for your approval: ORD1005 (Ravi), ORD1006 (Sita).
- Reorder: sugar 30 kg, tomatoes 27 kg. Message ready for Sai Traders:
  "Namaste, please send 30 kg sugar and 27 kg tomatoes today. - Sri Lakshmi Kirana"
```

## What I learned
- A supervisor + specialists is how you scale an agent system, like hiring staff.
- Workers must get **self-contained** tasks, because they don't see the main conversation.
- Giving each agent fewer, focused tools makes the whole system more reliable.
