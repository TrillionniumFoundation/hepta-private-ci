"""Publicly reproducible synthetic fixtures. No archive reads in these tests."""
from collections import Counter
from contextlib import closing
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from time import time
import unittest

from host import SHADOW
from .access import Gate, PRESENT, SUPPORT
from .consumer import Client
from .contract import METHODS
from .model import Model, add, zero
from .review import audit_one, evidence, trained
from .source import Session, boundary
from .stats import summary


class Read:
    def get_order_details(self, key):
        return self.db.orders[key]

    def get_product_details(self, key):
        return self.db.products[key]


def synthetic():
    db = dict(users={"a": dict(orders=["K"])}, orders={"K": dict(
        order_id="K", user_id="a", status="pending",
        items=[dict(item_id="m", product_id="p", name="marker", price=5, options={"hue": "grey"})])},
        products={"p": dict(product_id="p", variants={
            "m": dict(item_id="m", available=True, price=5, options={"hue": "grey"}),
            "n": dict(item_id="n", available=True, price=3, options={"hue": "red"}),
            "o": dict(item_id="o", available=True, price=6, options={"hue": "blue"}),
            "h": dict(item_id="h", available=False, price=1, options={"hue": "red"})})})
    seq = [dict(role="user", content="swap marker red"),
           dict(role="assistant", tool_calls=[dict(name="get_order_details", id="r", arguments={"order_id": "K"})]),
           dict(role="tool", error=False, id="r"),
           dict(role="assistant", tool_calls=[dict(name="get_product_details")]),
           dict(role="user", content="blue")]
    return db, seq


class Test(unittest.TestCase):
    def test_visible_prefix(self):
        db, seq = synthetic()
        log = Counter()
        s = Session(Read, db, "a", {"messages": seq}, lambda: True, log)
        self.assertEqual(s.cut, 3)
        self.assertNotIn("blue", s.text)
        self.assertEqual(len(s.read([0])[0][1]), 2)
        self.assertEqual(s.finish([[0, 0]]), Counter({("K", "m", "n"): 1}))
        with self.assertRaises(ValueError):
            s.finish([[0, 2]])
        seq[1]["tool_calls"].append(dict(name="get_product_details"))
        self.assertEqual(boundary(seq)[2], [])

    def test_independent_formula(self):
        db, seq = synthetic()
        session = Session(Read, db, "a", {"messages": seq}, lambda: True, Counter())
        steps = session.read([0])[0][1]
        training = [(0, session.fields[0][1], 1), (1, steps[0], 1), (1, steps[1], 0)]
        block = zero()
        for t, x, y in training:
            add(block, t, x, y)
        model = Model(dict(G=block, C=zero()))
        score = trained({"G": {"b": training, "a": [(1, steps[1], 1)]}, "C": {}}, "a")
        view = evidence(seq, db, "a")
        for k in METHODS:
            first, query = model.order(k, session.fields, 2)
            full, answer = model.finish(k, session.fields, first, [[0, steps]] if query else [])
            expect = audit_one(view, [("K", "m", "n")], k, 2, score)
            self.assertEqual(expect[:4], [first, query, full, answer])

    def test_purpose(self):
        with TemporaryDirectory() as tmp, closing(Gate(Path(tmp)/"db", True)) as gate:
            actor = token_hex(32)
            plain = gate.host.grant(actor, SHADOW, approved=True, until=int(time())+3600)
            with self.assertRaises(PermissionError):
                gate.check({PRESENT: [actor, plain]})
            with self.assertRaises(ValueError):
                gate.grant(PRESENT)
            grants = {PRESENT: gate.grant(PRESENT, approved=True), "G": gate.grant(SUPPORT, approved=True)}
            with closing(Gate(Path(tmp)/"db")) as checker:
                checker.check(grants)
                gate.withdraw(grants["G"])
                with self.assertRaises(PermissionError):
                    checker.check(grants)
            with self.assertRaises(PermissionError):
                Session(Read, *[synthetic()[0], "a", {"messages": synthetic()[1]}],
                        lambda: gate.check(grants), Counter())

    def test_authorized_change(self):
        with TemporaryDirectory() as tmp, closing(Gate(Path(tmp)/"db", True)) as gate:
            grants = {PRESENT: gate.grant(PRESENT, approved=True), "G": gate.grant(SUPPORT, approved=True)}
            service = Client(Path(tmp)/"db")
            with closing(service.gate):
                version = service.rpc(["fit", grants, {"G": zero()}])
                with self.assertRaises(ValueError):
                    service.rpc(["quote", version+1, "G", 1, []])
                service.rpc(["quote", version, "G", 1, []])
                gate.withdraw(grants[PRESENT])
                with self.assertRaises(PermissionError):
                    service.rpc(["final", version, []])

    def test_penalty(self):
        rows = {"a": [1, 0, 1, 1, 2, 1, 1], "b": [0, 1, 0, 1, 1, 1, 0]}
        result = summary([("a", 1), ("b", 1)], {m+"2": rows for m in METHODS})
        self.assertEqual(result["by_policy"]["G2"]["score"], -.025)

    def test_real_pipe(self):
        from collections import defaultdict
        from .run import client
        with TemporaryDirectory() as tmp, closing(Gate(Path(tmp)/"db", True)) as gate:
            grants = {PRESENT: gate.grant(PRESENT, approved=True), "G": gate.grant(SUPPORT, approved=True)}
            with client(Path(tmp)/"db", defaultdict(Counter)) as call:
                mark = call("fit", grants, {"G": zero()})
                self.assertEqual(call("quote", mark, "G", 1, [[0, [1]*11]]), [[0], [0]])
                gate.withdraw(grants["G"])
                self.assertEqual(call("final", mark, [[0, []]]), "denied")
