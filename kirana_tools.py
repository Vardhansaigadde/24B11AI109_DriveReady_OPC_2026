"""
kirana_tools.py - Pydantic models + the tools the AI agent can use.

Tools read and write the shop's data through store.py (Google Sheets or local CSV).
The LLM never does maths or invents prices: tools do that in Python.
"""

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pydantic import BaseModel, Field, ValidationError, field_validator

from store import Store

DELIVERY_FEE = 20
FREE_DELIVERY_ABOVE = 300

_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store


# ===============================================================
# Pydantic models: they describe and VALIDATE data
# ===============================================================
class OrderItem(BaseModel):
    item: str = Field(description="Item name, e.g. 'atta', 'milk', 'toor dal'")
    quantity: float = Field(gt=0, le=50, description="Quantity in the item's unit (kg, packet, litre, piece)")


class OrderRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=60)
    phone: str = Field(description="10-digit Indian mobile number")
    address: str = Field(min_length=5, description="Delivery address")
    items: list[OrderItem] = Field(min_length=1, max_length=25)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        digits = "".join(ch for ch in v if ch.isdigit())[-10:]
        if len(digits) != 10 or digits[0] not in "6789":
            raise ValueError("phone must be a valid 10-digit Indian mobile number")
        return digits


class BillLine(BaseModel):
    item: str
    quantity: float
    unit: str
    price: float
    amount: float


class Bill(BaseModel):
    lines: list[BillLine] = []
    problems: list[str] = []
    subtotal: float = 0
    delivery: float = 0
    total: float = 0

    def text(self) -> str:
        out = [f"{l.item} {l.quantity:g} {l.unit} x Rs {l.price:g} = Rs {l.amount:.2f}" for l in self.lines]
        out += [f"(!) {p}" for p in self.problems]
        out.append(f"Delivery: Rs {self.delivery:g} (free above Rs {FREE_DELIVERY_ABOVE})")
        out.append(f"TOTAL: Rs {self.total:.2f}")
        return "\n".join(out)

    def items_text(self) -> str:
        """Compact form saved in the Orders sheet, e.g. 'atta=2 kg; milk=3 packet'."""
        return "; ".join(f"{l.item}={l.quantity:g} {l.unit}" for l in self.lines)


def _as_items(items) -> list[OrderItem]:
    return [i if isinstance(i, OrderItem) else OrderItem.model_validate(i) for i in items]


def compute_bill(items) -> Bill:
    """Price every item from the inventory and check stock. Pure Python, no LLM."""
    store, bill = get_store(), Bill()
    for it in _as_items(items):
        row = store.find_item(it.item)
        if row is None:
            bill.problems.append(f"'{it.item}' is not sold in this shop")
        elif row["stock"] <= 0:
            bill.problems.append(f"{row['item']} is out of stock")
        elif it.quantity > row["stock"]:
            bill.problems.append(f"only {row['stock']:g} {row['unit']} of {row['item']} in stock")
        else:
            bill.lines.append(BillLine(item=row["item"], quantity=it.quantity, unit=row["unit"],
                                       price=row["price"], amount=round(row["price"] * it.quantity, 2)))
    bill.subtotal = round(sum(l.amount for l in bill.lines), 2)
    bill.delivery = 0 if (bill.subtotal >= FREE_DELIVERY_ABOVE or not bill.lines) else DELIVERY_FEE
    bill.total = bill.subtotal + bill.delivery
    return bill


def parse_items_text(text: str) -> list[tuple[str, float]]:
    """'atta=2 kg; milk=3 packet' -> [('atta', 2.0), ('milk', 3.0)]"""
    out = []
    for part in text.split(";"):
        if "=" in part:
            name, rest = part.split("=", 1)
            try:
                out.append((name.strip(), float(rest.strip().split()[0])))
            except (ValueError, IndexError):
                pass
    return out


def restock_order(order_id: str):
    """Put the items of a rejected/cancelled order back into stock."""
    store = get_store()
    order = store.get_order(order_id)
    if not order:
        return
    for name, qty in parse_items_text(order["items"]):
        row = store.find_item(name)
        if row:
            store.set_stock(row["item"], row["stock"] + qty)


def create_order(customer_id: str, customer_name: str, phone: str, address: str, items,
                 status: str = "PENDING") -> tuple[str | None, str]:
    """Validate + price + save an order and reserve stock. Returns (order_id or None, message)."""
    try:
        req = OrderRequest(customer_name=customer_name, phone=phone, address=address, items=_as_items(items))
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return None, f"ORDER NOT PLACED. Please ask the customer to fix: {problems}"

    bill = compute_bill(req.items)
    if not bill.lines:
        return None, "ORDER NOT PLACED. None of the items are available:\n" + bill.text()

    store = get_store()
    order_id = store.add_order(customer_id or req.phone, req.customer_name, req.phone, req.address,
                               bill.items_text(), bill.total, status)
    for line in bill.lines:                                  # reserve the stock
        row = store.find_item(line.item)
        store.set_stock(row["item"], row["stock"] - line.quantity)
    return order_id, f"ORDER PLACED: {order_id} (status: {status})\n{bill.text()}"


def _customer(config: RunnableConfig | None, fallback: str = "console") -> tuple[str, str]:
    """Who is chatting? Telegram passes customer_id / customer_name in the config."""
    conf = (config or {}).get("configurable", {})
    cid = str(conf.get("customer_id") or conf.get("thread_id") or fallback)
    return cid, str(conf.get("customer_name") or "")


# ===============================================================
# CUSTOMER TOOLS
# The docstring tells the LLM when to use each tool.
# ===============================================================
@tool
def list_items() -> str:
    """List all items the shop sells with price, unit and whether they are in stock."""
    rows = get_store().inventory()
    return "\n".join(
        f"{r['item']}: Rs {r['price']:g}/{r['unit']} - " + ("in stock" if r["stock"] > 0 else "OUT OF STOCK")
        for r in rows)


@tool
def get_price(item: str) -> str:
    """Get the price of one item. Works with English, Telugu or Hindi names (e.g. 'paalu', 'doodh')."""
    row = get_store().find_item(item)
    if not row:
        return f"'{item}' is not sold in this shop."
    return f"{row['item']}: Rs {row['price']:g} per {row['unit']}"


@tool
def check_stock(item: str) -> str:
    """Check if an item is in stock and how much is available."""
    row = get_store().find_item(item)
    if not row:
        return f"'{item}' is not sold in this shop."
    if row["stock"] <= 0:
        return f"{row['item']} is OUT OF STOCK."
    return f"{row['item']}: {row['stock']:g} {row['unit']} available."


@tool
def calculate_bill(items: list[OrderItem]) -> str:
    """Calculate the bill for a list of items and quantities. Use this before confirming any order."""
    return compute_bill(items).text()


@tool
def place_order(customer_name: str, phone: str, address: str, items: list[OrderItem],
                config: RunnableConfig) -> str:
    """Place the order AFTER the customer has seen the bill and said yes.
    Needs the customer's name, 10-digit phone number and delivery address."""
    customer_id, _ = _customer(config, fallback="")
    order_id, message = create_order(customer_id, customer_name, phone, address, items)
    if order_id:
        message += "\nThe shop owner will confirm the order shortly."
    return message


@tool
def order_status(order_id: str) -> str:
    """Check the status of an order by its order ID, e.g. ORD1001."""
    order = get_store().get_order(order_id.strip())
    if not order:
        return f"No order found with ID {order_id}."
    return f"{order['order_id']}: {order['status']} | {order['items']} | Total Rs {order['total']:g}"


@tool
def my_udhaar_balance(config: RunnableConfig) -> str:
    """Tell the customer how much credit (udhaar / baaki) they owe the shop."""
    customer_id, _ = _customer(config)
    row = get_store().udhaar(customer_id)
    if not row or row["balance"] <= 0:
        return "No pending udhaar. Balance is Rs 0."
    return f"Pending udhaar: Rs {row['balance']:g} (last updated {row['last_updated']})"


CUSTOMER_TOOLS = [list_items, get_price, check_stock, calculate_bill, place_order, order_status, my_udhaar_balance]


# ===============================================================
# OWNER TOOLS (for the shop owner's agents, Day-8 onwards)
# ===============================================================
@tool
def low_stock_report() -> str:
    """List items at or below their reorder level, with a suggested reorder quantity."""
    rows = get_store().low_stock()
    if not rows:
        return "All items are above their reorder level."
    return "\n".join(
        f"{r['item']}: {r['stock']:g} {r['unit']} left (reorder level {r['reorder_level']:g}) "
        f"-> suggest ordering {max(r['reorder_level'] * 3 - r['stock'], r['reorder_level']):g} {r['unit']}"
        for r in rows)


@tool
def update_stock(item: str, new_stock: float) -> str:
    """Set the stock of an item after new goods arrive (owner only)."""
    row = get_store().find_item(item)
    if not row:
        return f"'{item}' is not in the inventory."
    get_store().set_stock(row["item"], new_stock)
    return f"{row['item']} stock set to {new_stock:g} {row['unit']}."


@tool
def sales_summary(date: str = "") -> str:
    """Sales summary for a date (YYYY-MM-DD). Empty date = all orders so far."""
    rows = [o for o in get_store().orders() if o["date"].startswith(date)]
    if not rows:
        return f"No orders for {date or 'any date'}."
    by_status: dict[str, list] = {}
    for o in rows:
        by_status.setdefault(o["status"], []).append(o)
    lines = [f"Orders: {len(rows)}"]
    for status, orders in by_status.items():
        lines.append(f"{status}: {len(orders)} orders, Rs {sum(o['total'] for o in orders):g}")
    return "\n".join(lines)


@tool
def pending_orders() -> str:
    """List orders waiting for the owner's approval."""
    rows = get_store().orders("PENDING")
    if not rows:
        return "No pending orders."
    return "\n".join(f"{o['order_id']} | {o['customer_name']} | {o['items']} | Rs {o['total']:g}" for o in rows)


@tool
def udhaar_list() -> str:
    """List all customers who owe money (udhaar), highest first."""
    rows = sorted(get_store().all_udhaar(), key=lambda r: -r["balance"])
    if not rows:
        return "No one owes money."
    total = sum(r["balance"] for r in rows)
    return "\n".join(f"{r['customer_name']} ({r['customer_id']}): Rs {r['balance']:g}" for r in rows) + \
        f"\nTOTAL UDHAAR: Rs {total:g}"


@tool
def record_udhaar(customer_id: str, customer_name: str, amount: float) -> str:
    """Add credit for a customer (positive amount) or record a payment (negative amount). Owner only."""
    balance = get_store().change_udhaar(customer_id, customer_name, amount)
    action = "added" if amount > 0 else "payment recorded"
    return f"{customer_name}: Rs {abs(amount):g} {action}. New balance Rs {balance:g}."


OWNER_TOOLS = [low_stock_report, update_stock, sales_summary, pending_orders, udhaar_list, record_udhaar]
