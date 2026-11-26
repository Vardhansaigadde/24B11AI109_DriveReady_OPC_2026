# Day-4: Tools, Pydantic and Google Sheets

## Task
Give the agent **real tools** connected to a **Google Sheet** (the shop's database),
and use **Pydantic** to validate data before it is saved.

## Files
| File | What it does |
|---|---|
| `store.py` | Reads/writes the Google Sheet tabs: Inventory, Orders, Udhaar. Falls back to local CSV files if Sheets is not set up |
| `kirana_tools.py` | Pydantic models (`OrderItem`, `OrderRequest`, `Bill`) and the agent's tools |
| `task.py` | Demo of Sheets + Pydantic, then a chat with the agent |

## Why Google Sheets?
A kirana owner already understands a spreadsheet. They can open the sheet on their phone,
change a price or stock, and the agent uses the new value immediately. No database or app to learn.

## Tools the agent has
| Tool | Reads/Writes |
|---|---|
| `list_items` | reads Inventory |
| `get_price`, `check_stock` | reads Inventory (understands Telugu/Hindi names like *paalu*, *doodh*, *biyyam*) |
| `calculate_bill` | reads Inventory, Python calculates the total |
| `place_order` | validates with Pydantic, writes to **Orders**, reduces **stock** |
| `order_status` | reads Orders |
| `my_udhaar_balance` | reads Udhaar |

## Pydantic in this project
1. **Validation:** `OrderRequest` checks the name length, a real 10-digit Indian mobile number,
   address, and quantity > 0. Bad data is rejected with a clear message that the agent passes back to the customer.
2. **Tool inputs:** `calculate_bill(items: list[OrderItem])`. LangChain turns the Pydantic model into
   the JSON schema the LLM must follow.
3. **Structured output:** `llm.with_structured_output(ParsedOrder)` turns
   *"anna 2 kg biyyam, 1 litre nune, 6 guddu kavali"* into
   `{"items": [{"item": "rice", "quantity": 2}, ...], "language": "Mixed"}`.

## Google Sheets setup (free, about 10 minutes)
1. Go to **console.cloud.google.com** and create a project (e.g. `kirana-agent`).
2. **APIs & Services → Library**: enable **Google Sheets API** and **Google Drive API**.
3. **IAM & Admin → Service Accounts → Create service account** (any name, no role needed).
4. Open the service account → **Keys → Add key → Create new key → JSON**. Rename the downloaded file to
   `credentials.json` and put it in the **repo root** (it's in `.gitignore`, so it's never uploaded).
5. Create a new Google Sheet. Copy its ID from the URL: `docs.google.com/spreadsheets/d/`**`THIS_PART`**`/edit`
6. Click **Share** on the sheet and add the service account's email
   (the `client_email` inside `credentials.json`) as **Editor**.
7. Add to `.env`:
   ```
   GOOGLE_SHEET_ID=your_sheet_id
   GOOGLE_CREDENTIALS_FILE=credentials.json
   ```
On the first run the code creates the **Inventory**, **Orders** and **Udhaar** tabs and fills sample items.

> No time for setup? Leave `GOOGLE_SHEET_ID` empty and everything runs with local CSV files in `Day-4/data/`.

## How to run
```bash
pip install -r requirements.txt
python Day-4/task.py
```

## Sample run
```
Data is stored in: Google Sheets
Inventory has 15 items. Low stock: sugar, tomatoes

Invalid order rejected by Pydantic:
  - customer_name: String should have at least 2 characters
  - phone: Value error, phone must be a valid 10-digit Indian mobile number
  - items.0.quantity: Input should be greater than 0
Valid order accepted. Phone cleaned to: 9876543210

Message : anna 2 kg biyyam, 1 litre nune, 6 guddu kavali
Bill    :
rice 2 kg x Rs 60 = Rs 120.00
sunflower oil 1 litre x Rs 150 = Rs 150.00
eggs 6 piece x Rs 7 = Rs 42.00
Delivery: Rs 0 (free above Rs 300)
TOTAL: Rs 312.00

Customer: I want 2 kg atta and 3 paalu packets
   [tool] calculate_bill({'items': [{'item': 'atta', 'quantity': 2}, {'item': 'paalu', 'quantity': 3}]})
Agent: Your bill: atta Rs 110 + milk Rs 90 + delivery Rs 20 = Rs 220. Shall I place the order?
Customer: yes, Ravi, 9876543210, 12 Main Road Kakinada
   [tool] place_order(...)
Agent: Order ORD1001 placed! The shop will confirm it shortly.
```

## What I learned
- A tool is just a Python function with a good docstring and type hints.
- Pydantic catches bad data **before** it reaches the database.
- Google Sheets is a free, owner-friendly database for a small business.
