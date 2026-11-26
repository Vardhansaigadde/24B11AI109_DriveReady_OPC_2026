# Drive Ready – AI Agents | One Person Company (OPC) 2026

Daily tasks for the **One Person Company** AI Agents training program
(Department of Technical Training, Aditya University, 23 Nov – 5 Dec 2026).

## My OPC idea: Kirana Store AI Assistant

Small kirana (grocery) shops lose customers to quick-commerce apps.
I am building an AI agent that lets customers order from their local
kirana shop on WhatsApp/Telegram. It answers price and stock questions,
turns orders into a bill, and later tracks udhaar (credit) and stock.
Each day's task adds one piece to this agent.

## Progress

| Day | Topic | What I built |
|-----|-------|--------------|
| [Day-1](Day-1/) | How LLMs work and your first API call | Groq API key + first LLM call with LangChain |
| [Day-2](Day-2/) | Prompts, rules, JSON and Python basics | Rule-based shop prompt + order text to JSON + bill in Python |
| [Day-3](Day-3/) | Chat history and your first AI agent | Kirana agent with tools (price, stock, bill) and memory of the chat |

## Tech stack

- **LLM:** Groq API (free tier)
- **Framework:** LangChain
- **Language:** Python 3.10+

## Setup (once)

```bash
git clone <this-repo-url>
cd <repo-folder>
python -m venv venv
# Windows: venv\Scripts\activate    |   Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and paste your Groq API key into it.
`.env` is listed in `.gitignore`, so the key is never uploaded to GitHub.

Then run any day's task from the repo root, for example:

```bash
python Day-1/task.py
```
