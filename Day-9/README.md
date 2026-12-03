# Day-9: Capstone – Kirana AI agent on Telegram + Google Sheets + Gmail

## Task
Put everything together into a **real product** a kirana shop can use today.

## What it does
**For customers (Telegram)**
- Ask prices and stock in English, Telugu or Hindi: *"paalu rate enti?"*
- Order by **text or voice note**: *"2 kilo atta, 3 milk packets, 1 litre oil"*
- Get the bill, confirm, then get a message when the owner approves
- Ask timings, delivery area, offers, return policy (RAG from Day-5)
- Check their **udhaar** balance

**For the owner (Telegram + Gmail)**
- Every new order arrives on Telegram with **[Approve] [Reject]** buttons, plus an **email**
- Rejecting puts the items back in stock automatically
- Quick commands: `/orders` `/stock` `/udhaar` `/report`
- Or just chat with the AI manager: *"how much did we sell today?"*, *"Ravi paid 500"*
- **Daily report at 9:30 PM** on Telegram and Gmail: sales, pending orders, low stock, udhaar
- All data is in a **Google Sheet** the owner can open and edit on their phone

## Architecture
```mermaid
graph LR
    C([Customer<br/>Telegram text/voice]) --> B[Telegram bot<br/>task.py]
    B -->|voice| W[Groq Whisper<br/>speech to text]
    B --> CA[Customer agent<br/>Groq LLM + tools]
    CA --> T[Tools<br/>price, stock, bill, order, udhaar]
    CA --> R[RAG<br/>shop_info.md]
    T <--> GS[(Google Sheets<br/>Inventory / Orders / Udhaar)]
    B -->|new order + buttons| O([Owner<br/>Telegram])
    B -->|new order, daily report| G[Gmail]
    O -->|Approve / Reject| B
    O --> OA[Owner agent<br/>sales, stock, udhaar]
    OA <--> GS
```

## Files
| File | What it does |
|---|---|
| `task.py` | Telegram bot: commands, text/voice handling, owner buttons, daily report |
| `agents.py` | Customer agent and owner agent (LangChain `create_agent` + memory) |
| `notify.py` | Gmail sending (SMTP + App Password) and voice transcription (Groq Whisper) |
| `kirana_tools.py`, `store.py` | Tools + Google Sheets (Day-4) |
| `knowledge.py`, `shop_info.md` | RAG over shop information (Day-5) |

## Setup (all free)
### 1. Telegram bot
1. In Telegram, open **@BotFather** and send `/newbot`. Choose a name and a username ending in `bot`.
2. Copy the token into `.env`: `TELEGRAM_BOT_TOKEN=123456:ABC...`
3. Run the bot, send `/myid` to it, and put the number in `.env`: `OWNER_CHAT_ID=...`, then restart.

### 2. Google Sheets
Same as Day-4 (`GOOGLE_SHEET_ID` + `credentials.json`). Without it, local CSV files are used.

### 3. Gmail (optional)
1. Google Account → Security → turn on **2-Step Verification**.
2. Search **App passwords** → create one (e.g. "kirana bot") → copy the 16 letters.
3. `.env`:
   ```
   GMAIL_ADDRESS=yourshop@gmail.com
   GMAIL_APP_PASSWORD=abcd efgh ijkl mnop
   OWNER_EMAIL=owner@gmail.com
   ```

### 4. Run
```bash
pip install -r requirements.txt
python Day-9/task.py
```

## Testing alone (one Telegram account)
Your account is the owner. Send `/customermode` to chat like a customer, place an order,
then `/ownermode`. The order notification with the buttons arrives in the same chat.

## Demo script
1. Customer: *"Hi, what are your timings on Sunday?"* → answer from shop info
2. Customer (voice note): *"rendu kilo biyyam, oka litre nune"* → "I heard: ..." + bill
3. Customer: *"yes, Ravi, 9876543210, 12 Main Road"* → order placed
4. Owner phone: **NEW ORDER ORD1001** [Approve] [Reject] + email arrives
5. Owner taps **Approve** → customer gets *"Your order ORD1001 is CONFIRMED!"*
6. Owner: `/report` → full report on Telegram + Gmail
7. Open the Google Sheet: the order is in **Orders** and the stock went down in **Inventory**

## Cost
| Part | Cost |
|---|---|
| Groq LLM + Whisper | Free tier |
| Telegram Bot API | Free |
| Google Sheets API | Free |
| Gmail SMTP | Free |
| Hosting | Your laptop, or a free cloud tier |

## What I learned
- How to connect an agent to real channels (Telegram), real data (Sheets) and real notifications (Gmail).
- The owner stays in control with approval buttons (Day-7's idea in production).
- Voice input makes the agent usable for customers who don't like typing.
