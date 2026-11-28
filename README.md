# Day-5: Memory and RAG

## Task
1. **RAG:** answer shop questions from the shop's own document instead of the LLM guessing.
2. **Memory:** remember the conversation (short-term) and the customer (long-term, across restarts).

## Files
| File | What it does |
|---|---|
| `shop_info.md` | The shop's knowledge: timings, delivery area, payment/UPI, udhaar policy, returns, offers, bulk orders |
| `knowledge.py` | RAG pipeline: load, split, embed, store, search |
| `task.py` | RAG demo + agent with memory tools |
| `store.py`, `kirana_tools.py` | Shop data and tools from Day-4 |

## Part A – RAG (Retrieval-Augmented Generation)
An LLM doesn't know *this* shop's delivery area or return policy, and if you ask, it will guess.
RAG fixes that:

```
shop_info.md -> split into chunks -> embeddings (vectors) -> InMemoryVectorStore
question -> embed -> find 3 closest chunks -> LLM answers ONLY from those chunks
```

- **Splitting:** by `##` section, then `RecursiveCharacterTextSplitter` (500 chars, 50 overlap).
  Each chunk keeps its section title so it makes sense alone.
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` via `HuggingFaceEmbeddings`. It's free and runs
  on your laptop, with no API key.
- **Fallback:** if embeddings can't load, a keyword search is used, so the demo never breaks.
- The agent gets this as a tool, `search_shop_info`, and the prompt says *answer only from what it returns*.

## Part B – Memory
| Type | How | Lasts |
|---|---|---|
| **Short-term** | `InMemorySaver` checkpointer + `thread_id` = phone number | This run. We send only the new message; LangGraph keeps the history |
| **Long-term** | `remember_customer` / `recall_customer` tools + `data/customer_memory.json` | Forever (across restarts) |
| **Order history** | `recall_customer` also reads the customer's past orders from the Orders sheet | Forever |

So a returning customer gets: *"Welcome back Priya! Same as last time: 2 kg atta and 3 Heritage milk?"*

## How to run
```bash
pip install -r requirements.txt      # includes langchain-huggingface + sentence-transformers
python Day-5/task.py
```
The first run downloads the small embedding model (about 90 MB) once.

## Sample run
```
10 chunks loaded, using vector search (sentence-transformers/all-MiniLM-L6-v2)

Q: Do you deliver to Sarpavaram?
   -> [Home delivery] Home delivery: We deliver within 3 km of the shop: Main Road, Gandhi Nagar...

Enter your phone number to log in: 9876543210
   [tool] recall_customer({})
Agent: Hello! Welcome to Sri Lakshmi Kirana Store. How can I help you today?
Customer: Hi I'm Priya from 4-12 Gandhi Nagar. I always buy Heritage milk
   [tool] remember_customer({'fact': 'name', 'value': 'Priya'})
   [tool] remember_customer({'fact': 'address', 'value': '4-12 Gandhi Nagar'})
   [tool] remember_customer({'fact': 'preference', 'value': 'buys Heritage milk'})
Agent: Nice to meet you, Priya! I've noted your address and that you like Heritage milk.
Customer: do you deliver on sunday evening?
   [tool] search_shop_info({'question': 'Sunday timings delivery'})
Agent: On Sundays we are open only from 7 AM to 1 PM, so evening delivery isn't possible.

--- run again with the same phone number ---
   [tool] recall_customer({})
Agent: Welcome back, Priya! Would you like your usual Heritage milk today?
```

## What I learned
- RAG = **retrieve** the right facts, then let the LLM **write** the answer from them.
- Chunk size and keeping section titles matter for good retrieval.
- Short-term memory (checkpointer) and long-term memory (saved profile) solve different problems.
