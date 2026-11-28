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
| [Day-4](Day-4/) | Tools, Pydantic and Google Sheets | Tools that read/write a Google Sheet; Pydantic validates every order |
| [Day-5](Day-5/) | Memory and RAG | Answers from the shop's own info (RAG) + remembers customers |
| [Day-6](Day-6/) | Workflows with LangGraph | Fixed workflow: understand → route → act → reply, with a saved cart |
| [Day-7](Day-7/) | Hand-offs and owner approval | Big/credit orders wait for the owner; complaints go to a human |
| [Day-8](Day-8/) | An AI workforce with a supervisor | Supervisor + sales, inventory, accounts and support agents |
| [Day-9](Day-9/) | Capstone: Telegram, Google Sheets and Gmail | **Full product:** Telegram bot (text + voice), owner approval buttons, email reports |
| [Day-10](Day-10/) | Reliable, safe and affordable agents | Retries, fallback model, guardrails, rate limit, token tracking |
| [Day-11](Day-11/) | Test it, prove it, show it | 42 unit tests + evaluation scorecard |
| [Day-12](Day-12/) | Demo Day | Guided demo + pitch, business model, Q&A |

## Tech stack (all free)

| Part | Tool |
|---|---|
| LLM | Groq API (free tier) |
| Speech-to-text | Groq Whisper |
| Framework | LangChain + LangGraph |
| Data | Google Sheets (gspread), local CSV fallback |
| RAG embeddings | sentence-transformers (runs locally) |
| Channel | Telegram Bot API |
| Email | Gmail (SMTP + App Password) |
| Tests | pytest |
| Language | Python 3.10+ |

## Setup (once)

```bash
git clone <this-repo-url>
cd <repo-folder>
python -m venv venv
# Windows: venv\Scripts\activate    |   Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and paste your Groq API key into it.
`.env` and `credentials.json` are listed in `.gitignore`, so keys are never uploaded to GitHub.
Days 4–12 also use the Google Sheets, Telegram and Gmail settings explained in
[Day-4](Day-4/README.md) and [Day-9](Day-9/README.md). Without them, local CSV files are used.

Then run any day's task from the repo root, for example:

```bash
python Day-1/task.py
```
