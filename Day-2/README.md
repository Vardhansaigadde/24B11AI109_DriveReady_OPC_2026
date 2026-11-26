# Day-2: Prompts that work, rules, JSON and Python basics

## Task
Learn to write prompts with clear **rules**, and make the LLM return **JSON** that Python can use.

## What I built
Two parts, both for my kirana store assistant:

### Part A – Shop assistant that follows rules
A `ChatPromptTemplate` with:
- a **system message**: the assistant's role, 6 rules, shop timings and the price list
- a **human message**: the customer's question

Rules include: use only the given prices, say "not available" for unknown items,
reply in the customer's language (English/Telugu/Hindi), stay on topic, keep it short.
I test it with 4 questions, including an off-topic one and a Telugu-English mixed one.

### Part B – Order message to JSON to bill
1. The customer writes a normal message: *"2 kilo atta, half kg toor dal, 2 milk packets, 1 dozen eggs and one Maggi"*
2. The LLM converts it to JSON:
   ```json
   {"items": [{"name": "atta", "quantity": 2}, {"name": "toor dal", "quantity": 0.5},
              {"name": "milk", "quantity": 2}, {"name": "eggs", "quantity": 12}],
    "not_available": ["maggi"]}
   ```
3. `JsonOutputParser` turns the JSON text into a Python dictionary.
4. **Python** (not the LLM) calculates the bill, because LLMs can make maths mistakes.

## Concepts used
| Concept | Where |
|---|---|
| System vs human messages | `ChatPromptTemplate.from_messages` |
| Prompt variables | `{price_list}`, `{question}`, `{order}` |
| Escaping braces in templates | `{{ }}` in the JSON example |
| Chains (LCEL pipe) | `prompt \| llm \| parser` |
| Output parsers | `StrOutputParser`, `JsonOutputParser` |
| Python basics | dictionary, tuple, loops, f-strings, `json.dumps` |

## How to run
```bash
python Day-2/task.py
```

## Sample output
```
Customer : Do you have Maggi?
Assistant: Sorry, Maggi is not available right now.

Customer : Who won the cricket match yesterday?
Assistant: Sorry, I can only help with orders and questions about our shop.

------ BILL ------
atta            2 kg      x Rs 55   = Rs 110.00
toor dal        0.5 kg    x Rs 140  = Rs 70.00
milk            2 packet  x Rs 30   = Rs 60.00
eggs            12 piece  x Rs 7    = Rs 84.00
                                   TOTAL = Rs 324.00
Not available: maggi
Delivery: FREE
```
*(The LLM's wording will differ.)*

## What I learned
- A good prompt has a **role**, **clear numbered rules**, and the **data** the model needs.
- Temperature 0 makes the output more consistent, which matters for JSON.
- Use the LLM to **understand language**, and use Python for **calculations**.
