"""Separate per-purpose consent in a short-lived research host, never in a real user profile."""
from secrets import token_hex
from time import time

from host import Controller, LEARN, SHADOW
from stream_owner import opaque, require

SUPPORT = "visible-prefix-matches+train-local-variant-ranks"
PRESENT = "local-select+read-owned-variants+submit-review-only"
REVIEW = "local-independent-simulator-recheck"


class Gate:
    def __init__(self, path, create=False):
        self.host = Controller(path, "retail", create=create)
        if create:
            with self.host._transaction():
                self.host._store.db.execute("CREATE TABLE variant_approval(lease TEXT PRIMARY KEY, purpose TEXT)")

    def close(self):
        self.host.close()

    def grant(self, purpose, *, approved=False):
        require(approved is True and purpose in (SUPPORT, PRESENT, REVIEW), "missing approval")
        source = token_hex(32)
        token = self.host.grant(source, LEARN if purpose == SUPPORT else SHADOW,
                                approved=True, until=int(time())+3600)
        with self.host._transaction():
            self.host._store.db.execute("INSERT INTO variant_approval VALUES (?,?)", (opaque(token), purpose))
        return [source, token]

    def check(self, grants, role=PRESENT):
        require(role in grants, "purpose required")
        with self.host._transaction():
            for label, (source, token) in grants.items():
                scope = SUPPORT if label in ("G", "C") else role
                require(label in ("G", "C", role), "wrong role")
                self.host._authorize(opaque(source), opaque(token), LEARN if scope == SUPPORT else SHADOW)
                item = self.host._store.db.execute(
                    "SELECT purpose FROM variant_approval WHERE lease=?", (opaque(token),)).fetchone()
                if item != (scope,):
                    raise PermissionError("extra approval absent")

    def withdraw(self, record):
        source, token = record
        require(self.host.withdraw(source) == 1, "withdraw active source")
        with self.host._transaction():
            self.host._store.db.execute("DELETE FROM variant_approval WHERE lease=?", (opaque(token),))
