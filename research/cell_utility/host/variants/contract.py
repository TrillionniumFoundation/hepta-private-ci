"""Pinned public materials, allowed vocabulary and the test contract. No projection logic."""
from prefix import PINS

HASHES = {
    "src/tau2/domains/retail/tools.py": "d0a9afdd44dbb1e7b1b4d19e0acf8ba9e3c99db78f775383a4b63fe5b0ccf52a",
    "data/tau2/domains/retail/db.json": "413a65160adbdb5fde0ffc0015c49b6d70250b10c18128de169b597af7766765",
    "data/tau2/domains/retail/policy.md": "2c9652afbce57d6e087768d37cda64d31c53d50b3e3225cfdb791bac66466467",
}
FILES = {k: next(n for n in PINS if n.startswith(t+"-") and "_retail_" in n)
         for k, t in zip("GCO", ("gpt", "claude", "o4"))}
ALTER = {"modify_pending_order_items": "pending", "exchange_delivered_order_items": "delivered"}
CHANGES = set(ALTER) | {"modify_pending_order_address", "modify_pending_order_payment",
                        "cancel_pending_order", "return_delivered_order_items"}
CUT = CHANGES | {"get_product_details", "get_item_details", "transfer_to_human_agents",
                 "modify_user_address"}
INTENT = frozenset("swap switch exchange change modify replace instead different".split())
CHEAP = frozenset("cheapest cheaper least lowest inexpensive affordable".split())
METHODS = ("N", "R", "L", "G", "C", "M", "RM", "MR")
BUDGETS = (1, 2, 0)  # 0 denotes exhaustive.
Q = 1_000_000
