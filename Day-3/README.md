# Day-3: Chat history and your first AI agent

## Task
1. Understand **chat history**: how an LLM "remembers" a conversation.
2. Build a first **AI agent** with LangChain that uses tools.

## Part A – Why history matters
An LLM API is **stateless**: each call is independent, so it forgets everything you sent before.

| Without history | With history |
|---|---|
| Call 1: "My name is Ravi..." | Keep a list: `[System, Human, AI, Human]` |
| Call 2: "What is my name?" → *"I don't know your name."* | Send the **whole list** each time → *"Your name is Ravi and your store is in Kakinada."* |

So memory = saving the messages in a list and sending them again on every call.
Message types: `SystemMessage` (rules), `HumanMessage` (user), `AIMessage` (model reply), `ToolMessage` (tool result).

## Part B – Kirana AI agent
**Agent = LLM + tools + a loop.** The LLM decides which tool to call, LangChain runs the
Python function, the result goes back to the LLM, and this repeats until it can answer.

```
Customer: "2 kg atta and 3 milk, total?"
   -> LLM decides: call calculate_bill({"atta": 2, "milk": 3})
   -> Python runs the tool -> "TOTAL: Rs 220.00"
   -> LLM replies to the customer using that result
```

### Tools (made with `@tool`)
| Tool | What it does |
|---|---|
| `get_price(item)` | Price and unit of an item |
| `check_stock(item)` | Whether the item is in stock, and how much |
| `calculate_bill(items)` | Bill with stock check, delivery charge and total |

The **docstring** of each tool tells the LLM when to use it.
The agent is created with `create_agent(llm, tools=[...], system_prompt=...)` (LangChain 1.x),
and the chat loop keeps the full `messages` list as **history**, so the agent remembers earlier
items in the same conversation.

## How to run
```bash
python Day-3/task.py
```

## Sample conversation
```
Customer: Is sugar available?
   [tool call] check_stock({'item': 'sugar'})
   [tool result] sugar is OUT OF STOCK.
Agent: Sorry, sugar is out of stock right now. Would you like anything else?

Customer: ok, I want 2 kg atta and 3 milk packets
   [tool call] calculate_bill({'items': {'atta': 2, 'milk': 3}})
   [tool result] atta 2 kg x Rs 55 = Rs 110.00 | milk 3 packet x Rs 30 = Rs 90.00 | Delivery: Rs 20 (free above Rs 300) | TOTAL: Rs 220.00
Agent: Your total is Rs 220 (including Rs 20 delivery). Shall I confirm the order?

Customer: add 1 litre sunflower oil also
   [tool call] calculate_bill({'items': {'atta': 2, 'milk': 3, 'sunflower oil': 1}})
   ...
Agent: Updated total: Rs 350, and delivery is free!
```
The last turn shows **memory**: the agent remembered the atta and milk from earlier.
*(Exact wording will differ.)*

## What I learned
- LLMs don't remember anything; **we** keep the history and send it each time.
- An agent is different from a chatbot because it can **take actions** with tools.
- Good tool names and docstrings help the LLM pick the right tool.
- Tools keep facts (prices, stock, totals) accurate, because they come from code, not the LLM's guess.
