"""
store.py - where the shop's data lives.

Uses Google Sheets if GOOGLE_SHEET_ID and a service-account key file are set in .env.
Otherwise it falls back to local CSV files in a "data" folder, so the code always runs.

Sheets (tabs) used:
  Inventory : item, aliases, price, unit, stock, reorder_level
  Orders    : order_id, date, customer_id, customer_name, phone, address, items, total, status
  Udhaar    : customer_id, customer_name, balance, last_updated
"""

import csv
import os
from datetime import datetime
from pathlib import Path

SCHEMAS = {
    "Inventory": ["item", "aliases", "price", "unit", "stock", "reorder_level"],
    "Orders": ["order_id", "date", "customer_id", "customer_name", "phone",
               "address", "items", "total", "status"],
    "Udhaar": ["customer_id", "customer_name", "balance", "last_updated"],
}

# Sample data for a kirana store. Aliases help match Telugu / Hindi names.
SEED_INVENTORY = [
    ["atta", "godhuma pindi,gehu ka atta,wheat flour", 55, "kg", 40, 10],
    ["rice", "biyyam,chawal,sona masoori", 60, "kg", 100, 20],
    ["sugar", "chakkera,cheeni,chini", 45, "kg", 0, 10],
    ["toor dal", "kandi pappu,arhar dal,pappu,dal", 140, "kg", 15, 5],
    ["milk", "paalu,doodh,dudh", 30, "packet", 25, 10],
    ["curd", "perugu,dahi", 35, "packet", 12, 5],
    ["sunflower oil", "nune,tel,oil", 150, "litre", 10, 5],
    ["eggs", "guddu,anda,egg", 7, "piece", 120, 30],
    ["bread", "pav", 40, "packet", 8, 5],
    ["tea powder", "tea,chai patti,chai", 120, "packet", 6, 3],
    ["salt", "uppu,namak", 25, "packet", 30, 10],
    ["onions", "ullipaya,pyaz,onion", 40, "kg", 50, 15],
    ["tomatoes", "tomato,tamatar", 30, "kg", 3, 10],
    ["surf excel", "surf,detergent,washing powder", 120, "packet", 5, 3],
    ["maggi", "noodles", 14, "packet", 48, 12],
]

NUMERIC_FIELDS = {"price", "stock", "reorder_level", "total", "balance"}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clean(record: dict) -> dict:
    """Sheets/CSV give strings sometimes; turn number columns into floats."""
    return {k: (_num(v) if k in NUMERIC_FIELDS else str(v)) for k, v in record.items()}


# ---------------------------------------------------------------
# Two storage backends with the same 3 methods: records(), append(), update()
# ---------------------------------------------------------------
class CSVTable:
    def __init__(self, folder: Path, name: str, headers: list[str]):
        self.path = folder / f"{name}.csv"
        self.headers = headers
        if not self.path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(headers)

    def records(self) -> list[dict]:
        with open(self.path, newline="", encoding="utf-8") as f:
            return [_clean(r) for r in csv.DictReader(f)]

    def append(self, row: dict):
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([_fmt(row.get(h, "")) for h in self.headers])

    def append_many(self, rows: list[list]):
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)

    def update(self, key_field: str, key_value: str, changes: dict) -> bool:
        rows = self.records()
        found = False
        for r in rows:
            if str(r[key_field]) == str(key_value):
                r.update(changes)
                found = True
        if found:
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=self.headers)
                w.writeheader()
                for r in rows:
                    w.writerow({h: _fmt(r.get(h, "")) for h in self.headers})
        return found


class SheetTable:
    def __init__(self, spreadsheet, name: str, headers: list[str]):
        import gspread
        self.headers = headers
        try:
            self.ws = spreadsheet.worksheet(name)
        except gspread.WorksheetNotFound:
            self.ws = spreadsheet.add_worksheet(title=name, rows=1000, cols=len(headers))
            self.ws.append_row(headers)

    def records(self) -> list[dict]:
        return [_clean(r) for r in self.ws.get_all_records()]

    def append(self, row: dict):
        self.ws.append_row([_fmt(row.get(h, "")) for h in self.headers])

    def append_many(self, rows: list[list]):
        self.ws.append_rows(rows)

    def update(self, key_field: str, key_value: str, changes: dict) -> bool:
        for i, r in enumerate(self.ws.get_all_records()):
            if str(r[key_field]) == str(key_value):
                for field, value in changes.items():
                    self.ws.update_cell(i + 2, self.headers.index(field) + 1, _fmt(value))
                return True
        return False


def _fmt(value):
    """Write 3.0 as 3 so the sheet looks clean."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


# ---------------------------------------------------------------
# The Store: shop-level functions used by the agent's tools
# ---------------------------------------------------------------
class Store:
    def __init__(self, data_folder: Path | None = None):
        sheet_id = os.getenv("GOOGLE_SHEET_ID", "").strip()
        creds = _find_file(os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json"))

        if sheet_id and creds:
            import gspread
            spreadsheet = gspread.service_account(filename=str(creds)).open_by_key(sheet_id)
            self.tables = {n: SheetTable(spreadsheet, n, h) for n, h in SCHEMAS.items()}
            self.backend = "Google Sheets"
        else:
            folder = data_folder or Path(__file__).parent / "data"
            self.tables = {n: CSVTable(folder, n, h) for n, h in SCHEMAS.items()}
            self.backend = f"local CSV files ({folder})"

        if not self.tables["Inventory"].records():
            self.tables["Inventory"].append_many(SEED_INVENTORY)

    # ---------- inventory ----------
    def inventory(self) -> list[dict]:
        return self.tables["Inventory"].records()

    def find_item(self, name: str) -> dict | None:
        """Match 'Atta', 'paalu', 'toor dal 1kg' etc. to an inventory row."""
        name = name.strip().lower()
        if not name:
            return None
        items = self.inventory()
        for row in items:                                   # 1. exact name
            if row["item"].lower() == name:
                return row
        for row in items:                                   # 2. exact alias
            aliases = [a.strip().lower() for a in row["aliases"].split(",") if a.strip()]
            if name in aliases:
                return row
        for row in items:                                   # 3. partial match
            words = [row["item"].lower()] + [a.strip().lower() for a in row["aliases"].split(",") if a.strip()]
            if any(w in name or name in w for w in words if len(w) >= 3):
                return row
        return None

    def set_stock(self, item: str, new_stock: float):
        self.tables["Inventory"].update("item", item, {"stock": max(new_stock, 0)})

    def low_stock(self) -> list[dict]:
        return [r for r in self.inventory() if r["stock"] <= r["reorder_level"]]

    # ---------- orders ----------
    def orders(self, status: str | None = None) -> list[dict]:
        rows = self.tables["Orders"].records()
        return [r for r in rows if status is None or r["status"].upper() == status.upper()]

    def add_order(self, customer_id: str, customer_name: str, phone: str, address: str,
                  items_text: str, total: float, status: str = "PENDING") -> str:
        order_id = f"ORD{len(self.tables['Orders'].records()) + 1001}"
        self.tables["Orders"].append({
            "order_id": order_id, "date": _now(), "customer_id": customer_id,
            "customer_name": customer_name, "phone": phone, "address": address,
            "items": items_text, "total": total, "status": status,
        })
        return order_id

    def get_order(self, order_id: str) -> dict | None:
        return next((r for r in self.orders() if r["order_id"].upper() == order_id.upper()), None)

    def set_order_status(self, order_id: str, status: str) -> bool:
        return self.tables["Orders"].update("order_id", order_id.upper(), {"status": status})

    def customer_orders(self, customer_id: str) -> list[dict]:
        return [r for r in self.orders() if r["customer_id"] == str(customer_id)]

    # ---------- udhaar (credit) ----------
    def udhaar(self, customer_id: str) -> dict | None:
        return next((r for r in self.tables["Udhaar"].records()
                     if r["customer_id"] == str(customer_id)), None)

    def all_udhaar(self) -> list[dict]:
        return [r for r in self.tables["Udhaar"].records() if r["balance"] > 0]

    def change_udhaar(self, customer_id: str, customer_name: str, amount: float) -> float:
        """amount > 0 adds credit, amount < 0 records a payment. Returns the new balance."""
        row = self.udhaar(customer_id)
        if row is None:
            balance = max(amount, 0)
            self.tables["Udhaar"].append({"customer_id": customer_id, "customer_name": customer_name,
                                          "balance": balance, "last_updated": _now()})
        else:
            balance = max(row["balance"] + amount, 0)
            self.tables["Udhaar"].update("customer_id", customer_id,
                                         {"balance": balance, "last_updated": _now()})
        return balance


def _find_file(name: str) -> Path | None:
    """Look for the credentials file in the current folder, this folder, and the repo root."""
    here = Path(__file__).parent
    for p in (Path(name), here / name, here.parent / name):
        if p.is_file():
            return p
    return None
