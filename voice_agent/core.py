"""Core voice-ordering agent: catalog search, intent/entity parsing,
dialogue state machine with confirmation, and order creation.

Dependency-light (standard library) so the conversation logic is testable
offline from simulated voice transcripts. In production the same dialogue
core sits behind Amazon Lex (NLU), Amazon Transcribe (speech-to-text) and
Amazon Polly (text-to-speech) -- see adapters.py.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from enum import Enum

# ---------------------------------------------------------------- catalog
CATEGORIES = {
    "Beverages": ["Cola", "Orange Juice", "Cold Coffee", "Green Tea", "Mineral Water"],
    "Snacks": ["Potato Chips", "Roasted Peanuts", "Chocolate Bar", "Cookies", "Trail Mix"],
    "Dairy": ["Toned Milk", "Curd Cup", "Cheese Slices", "Butter", "Paneer"],
    "Staples": ["Basmati Rice", "Wheat Flour", "Toor Dal", "Sugar", "Sunflower Oil"],
    "Personal Care": ["Shampoo", "Soap Bar", "Toothpaste", "Hand Wash", "Body Lotion"],
    "Home Care": ["Detergent", "Dish Gel", "Floor Cleaner", "Glass Cleaner", "Tissue Pack"],
}
VARIANTS = ["Classic", "Premium", "Family Pack", "Value Pack", "Mini"]
SIZES = ["250ml", "500ml", "1L", "200g", "500g", "1kg", "5kg", "Pack of 6", "Pack of 12"]


@dataclass
class Product:
    sku: str
    name: str
    category: str
    price: float  # INR, distributor price
    stock: int


def generate_catalog(target_skus: int = 5000) -> list[Product]:
    """Deterministically generate a distributor catalog.

    The production catalog holds 5,000+ SKUs; generating it keeps this repo
    self-contained while exercising the same search code paths at scale.
    """
    products: list[Product] = []
    combos = [(cat, base, var, size)
              for cat, bases in CATEGORIES.items()
              for base in bases for var in VARIANTS for size in SIZES]
    i = 0
    while len(products) < target_skus:
        cat, base, var, size = combos[i % len(combos)]
        cycle = i // len(combos)
        suffix = f" {cycle + 1}" if cycle else ""
        price = round(20 + ((i * 37) % 480) + (i % 7) * 0.5, 2)
        products.append(Product(
            sku=f"SKU-{i + 1:05d}",
            name=f"{base} {var} {size}{suffix}",
            category=cat, price=price, stock=50 + (i * 13) % 950))
        i += 1
    return products


class Catalog:
    def __init__(self, products: list[Product]):
        self.products = products
        self._by_sku = {p.sku: p for p in products}

    def get(self, sku: str) -> Product | None:
        return self._by_sku.get(sku)

    def search(self, query: str, limit: int = 5) -> list[Product]:
        """Token-overlap search with prefix matching (voice transcripts are
        noisy, so partial words like 'chocol' still match 'Chocolate')."""
        qtokens = re.findall(r"[a-z0-9]+", query.lower())
        if not qtokens:
            return []
        scored = []
        for p in self.products:
            name_tokens = re.findall(r"[a-z0-9]+", p.name.lower())
            score = 0.0
            for qt in qtokens:
                if qt in name_tokens:
                    score += 2.0
                elif any(nt.startswith(qt) for nt in name_tokens):
                    score += 1.0
            if score:
                scored.append((score, -len(p.name), p))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [p for _, _, p in scored[:limit]]


# ---------------------------------------------------------------- parsing
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
                "twenty five": 25, "fifty": 50, "hundred": 100}
FILLER = {"please", "order", "add", "i", "want", "need", "get", "me", "give",
         "of", "the", "a", "an", "units", "unit", "pieces", "piece", "pcs",
         "cases", "case", "boxes", "box", "packs", "pack", "cartons"}


@dataclass
class ParsedOrder:
    product_query: str
    quantity: int | None


def parse_order_utterance(text: str) -> ParsedOrder:
    """Extract quantity + product phrase from e.g.
    'order 20 cases of cola classic 500ml please' / 'add fifty toned milk'."""
    lowered = text.lower().strip()
    quantity = None
    m = re.search(r"\b(\d+)\b", lowered)
    if m:
        quantity = int(m.group(1))
        lowered = lowered[:m.start()] + " " + lowered[m.end():]
    else:
        for word, value in sorted(NUMBER_WORDS.items(), key=lambda kv: -len(kv[0])):
            if re.search(rf"\b{word}\b", lowered):
                quantity = value
                lowered = re.sub(rf"\b{word}\b", " ", lowered, count=1)
                break
    tokens = [t for t in re.findall(r"[a-z0-9]+", lowered) if t not in FILLER]
    return ParsedOrder(product_query=" ".join(tokens), quantity=quantity)


# ---------------------------------------------------------------- dialogue
class State(Enum):
    IDLE = "idle"
    AWAITING_QUANTITY = "awaiting_quantity"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    DONE = "done"


@dataclass
class OrderLine:
    product: Product
    quantity: int

    @property
    def amount(self) -> float:
        return round(self.product.price * self.quantity, 2)


@dataclass
class Order:
    order_id: str
    distributor_id: str
    lines: list[OrderLine]
    status: str = "confirmed"

    @property
    def total(self) -> float:
        return round(sum(l.amount for l in self.lines), 2)


@dataclass
class Reply:
    text: str
    state: State
    order: Order | None = None
    options: list[Product] = field(default_factory=list)


YES = {"yes", "yeah", "confirm", "confirmed", "ok", "okay", "correct", "place it"}
NO = {"no", "cancel", "wrong", "stop", "never mind"}


class VoiceOrderingAgent:
    """One instance per distributor call/session."""

    def __init__(self, catalog: Catalog, distributor_id: str = "DIST-1001"):
        self.catalog = catalog
        self.distributor_id = distributor_id
        self.state = State.IDLE
        self.cart: list[OrderLine] = []
        self._pending: Product | None = None

    def handle(self, utterance: str) -> Reply:
        text = utterance.lower().strip()
        if self.state is State.AWAITING_CONFIRMATION:
            return self._handle_confirmation(text)
        if self.state is State.AWAITING_QUANTITY:
            return self._handle_quantity(text)
        if any(w in text for w in ("checkout", "place order", "that's all", "done")):
            return self._ask_confirmation()
        return self._handle_new_item(utterance)

    # -- states ---------------------------------------------------------
    def _handle_new_item(self, utterance: str) -> Reply:
        parsed = parse_order_utterance(utterance)
        matches = self.catalog.search(parsed.product_query)
        if not matches:
            return Reply(f"Sorry, I couldn't find '{parsed.product_query}' "
                         "in the catalog. Please try another product name.",
                         self.state)
        product = matches[0]
        if parsed.quantity is None:
            self._pending = product
            self.state = State.AWAITING_QUANTITY
            return Reply(f"How many units of {product.name} "
                         f"({product.sku}, Rs {product.price:.2f} each) "
                         "would you like?", self.state, options=matches)
        return self._add_to_cart(product, parsed.quantity, matches)

    def _handle_quantity(self, text: str) -> Reply:
        parsed = parse_order_utterance(text)
        if parsed.quantity is None or self._pending is None:
            return Reply("Please tell me the quantity, for example 'twenty'.",
                         self.state)
        product, self._pending = self._pending, None
        self.state = State.IDLE
        return self._add_to_cart(product, parsed.quantity, [product])

    def _add_to_cart(self, product: Product, quantity: int,
                     matches: list[Product]) -> Reply:
        if quantity > product.stock:
            return Reply(f"Only {product.stock} units of {product.name} are "
                         f"in stock. Please order {product.stock} or fewer.",
                         self.state, options=matches)
        self.cart.append(OrderLine(product, quantity))
        total = sum(l.amount for l in self.cart)
        return Reply(f"Added {quantity} x {product.name} "
                     f"(Rs {product.price * quantity:.2f}). Cart total "
                     f"Rs {total:.2f}. Add another item or say 'place order'.",
                     State.IDLE, options=matches)

    def _ask_confirmation(self) -> Reply:
        if not self.cart:
            return Reply("Your cart is empty. Tell me a product to order.",
                         State.IDLE)
        self.state = State.AWAITING_CONFIRMATION
        lines = "; ".join(f"{l.quantity} x {l.product.name}" for l in self.cart)
        total = sum(l.amount for l in self.cart)
        return Reply(f"Please confirm your order: {lines}. "
                     f"Total Rs {total:.2f}. Say yes to confirm or no to cancel.",
                     self.state)

    def _handle_confirmation(self, text: str) -> Reply:
        if text in YES or any(w in text for w in ("yes", "confirm")):
            order = Order(order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
                          distributor_id=self.distributor_id,
                          lines=list(self.cart))
            self.cart.clear()
            self.state = State.DONE
            return Reply(f"Order {order.order_id} confirmed for "
                         f"Rs {order.total:.2f}. Thank you!",
                         self.state, order=order)
        if text in NO or "cancel" in text:
            self.cart.clear()
            self.state = State.IDLE
            return Reply("Order cancelled. Tell me a product to start again.",
                         self.state)
        return Reply("Please say yes to confirm or no to cancel.", self.state)
