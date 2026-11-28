# Day-6: Workflows with LangGraph

## Task
Build the kirana assistant as a **LangGraph workflow**: a fixed graph of steps where the
LLM only understands and writes, and Python does the real work.

## Agent vs workflow
| Day-3/4/5 agent | Day-6 workflow |
|---|---|
| LLM decides which tools to call, in a loop | **We** decide the steps; the LLM fills in the blanks |
| Flexible, but can loop or skip steps | Predictable: the same input always takes the same path |
| Many LLM calls per message | Exactly **2 LLM calls** per message (cheaper, faster) |
| Hard to test | Each node is a normal function, easy to test |

For a shop, predictable is better: an order should **always** be priced by Python and
**never** placed without the customer's name, phone and address.

## The graph
```mermaid
graph TD
    START([start]) --> understand
    understand -->|price_or_stock| lookup
    understand -->|add_to_cart| add_to_cart
    understand -->|remove_from_cart| remove_from_cart
    understand -->|show_bill| show_bill
    understand -->|confirm_order| confirm_order
    understand -->|shop_info| shop_info
    understand -->|udhaar| udhaar
    understand -->|complaint| complaint
    understand -->|greeting / other| small_talk
    lookup --> respond
    add_to_cart --> respond
    remove_from_cart --> respond
    show_bill --> respond
    confirm_order --> respond
    shop_info --> respond
    udhaar --> respond
    complaint --> respond
    small_talk --> respond
    respond --> END([end])
```
`task.py` also generates this automatically with `app.get_graph().draw_mermaid()` and saves it to `graph.md`.

## How it works
1. **State** (`TypedDict`): messages, intent, items, language, **cart**, customer details, facts.
   The checkpointer saves the state per `thread_id`, so the **cart survives between messages**.
2. **understand** (LLM call 1): `with_structured_output(Understanding)` returns the intent, items,
   language and any name/phone/address. Pydantic `Literal` limits the intent to 10 allowed values.
3. **Router** (`add_conditional_edges`): picks the next node from the intent.
4. **Work nodes** (pure Python): look up prices, update the cart, compute the bill, place the order
   (`create_order` validates with Pydantic), search shop info (RAG from Day-5), check udhaar.
5. **respond** (LLM call 2): writes a short reply in the customer's language using **only the facts**.

## How to run
```bash
python Day-6/task.py
```

## Sample run
```
Customer: 2 kg atta and 3 paalu
   [route] add_to_cart -> add_to_cart | cart: {'atta': 2.0, 'milk': 3.0}
Agent: Added! atta 2 kg (Rs 110) + milk 3 packets (Rs 90) + delivery Rs 20 = Rs 220. Anything else?
Customer: add 1 litre oil
   [route] add_to_cart -> add_to_cart | cart: {'atta': 2.0, 'milk': 3.0, 'sunflower oil': 1.0}
Agent: Added sunflower oil. New total Rs 350, and delivery is free! Shall I confirm?
Customer: yes confirm
   [route] confirm_order -> confirm_order | cart: {...}
Agent: Sure! Please share your name, phone number and delivery address.
Customer: Ravi, 9876543210, 12 Main Road
   [route] confirm_order -> confirm_order | cart: {}
Agent: Order ORD1002 placed for Rs 350. Thank you, Ravi!
```

## What I learned
- LangGraph = **State + Nodes + Edges**. Conditional edges make decisions.
- Use the LLM for language (understanding and replying) and Python for business logic.
- A checkpointer gives each customer their own saved state (cart, details).
