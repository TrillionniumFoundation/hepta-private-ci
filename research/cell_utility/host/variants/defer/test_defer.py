"""Invented local conversations, independent accounting and withdrawal checks."""
from collections import Counter, defaultdict
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..access import PRESENT
from ..source import boundary
from ..test_variants import Read
from ..whole.approval import Waiting
from ..whole.service import context, matrix, references
from ..whole.test_whole import example, grant
from .ledger import logbook, old_cost
from .run import client, withdraw
from .service import play, settle
from .verify import material, school, theory
from .worker import Shift


def simple():
    db, ep, calls = example()
    seq = ep["messages"]
    seq[3]["tool_calls"][0]["arguments"] = dict(product_id="p")
    seq.insert(4, dict(role="tool", id="p", error=False))
    return db, ep, calls


class TestDefer(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.path = Path(tmp)/"db"
        self.gate = self.enterContext(closing(Waiting(self.path, True)))
        self.rights = grant(self.gate)
        self.actor = Shift(self.path)
        self.enterContext(closing(self.actor.gate))
        self.table = {"G": matrix(), "C": matrix()}
        self.version = self.actor.rpc(["fit", self.rights, self.table])

    def exercise(self, db, ep, calls, reader=Read, modes="LWA", tag="S11"):
        approve = lambda: self.gate.check_wait(self.rights, PRESENT)
        records = {}
        seq = ep["messages"]
        cut = boundary(seq)[0]
        truth, valid = references(db, calls)
        cell = context(db, "a", ep, approve)
        prefix, state = material(seq, db, "a", approve)
        self.assertEqual(prefix, logbook(seq, cut, approve, False)[0])
        for mode in modes:
            mark, outcome = play(reader, db, "a", ep, approve, lambda *args: self.actor.rpc(args),
                                 self.version, mode+"."+tag, cell, cut)
            fee = settle(mark, outcome, prefix, truth, valid)
            pair, released = theory(mode, tag if cell >= 0 else "N", state, prefix, valid,
                                    list(truth.elements()))
            self.assertEqual([mark, fee], pair)
            self.assertEqual(sorted(outcome.elements()), released)
            records[mode] = (mark, fee)
        return records

    def test_equivalence(self):
        for tag in ("P11", "R20", "S21", "F11", "U11"):
            data = self.exercise(*simple(), tag=tag)
            self.assertEqual(data["W"][1], data["L"][1])
        data = self.exercise(*simple())
        self.assertEqual(data["W"][1]["cents"], 96)
        self.assertEqual(data["W"][1]["history_cents"], 95)

    def test_unanswered(self):
        db, ep, calls = simple()
        del ep["messages"][5]

        def forbidden():
            raise AssertionError("no tool")

        data = self.exercise(db, ep, calls, forbidden, "WA")
        self.assertEqual(data["W"][1]["cents"], -4)
        result = self.exercise(db, ep, calls)
        self.assertEqual(result["L"][1]["cents"], -6)

    def test_restrictions(self):
        for variant in ("error", "absent", "other", "prior", "outside"):
            db, ep, calls = simple()
            seq = ep["messages"]
            tool = seq[3]["tool_calls"][0]
            if variant == "error":
                seq[4]["error"] = True
            if variant == "absent":
                del seq[4]
            if variant == "other":
                tool["name"] = "get_item_details"
            if variant == "prior":
                seq[4]["id"] = tool["id"] = "r"
            if variant == "outside":
                tool["arguments"]["product_id"] = "unknown"
            data = self.exercise(db, ep, calls)
            mark, _ = data["W"]
            self.assertEqual((mark["arrived"], mark["usable"], mark["products"]), (1, 0, 0))
            self.assertEqual(data["L"][0]["selected"], [])

    def test_stop_batch(self):
        db, ep, calls = simple()
        seq = ep["messages"]
        seq[3]["tool_calls"].append(dict(id="y", name="modify_pending_order_payment"))
        data = self.exercise(db, ep, calls)
        mark, cost = data["W"]
        self.assertEqual(mark["bill"]["incomplete"], 1)
        self.assertEqual(mark["bill"]["count"], 1)
        self.assertEqual((cost["cents"], mark["arrived"]), (-4, 0))

    def test_repeated(self):
        db, ep, calls = simple()
        seq = ep["messages"]
        tool = deepcopy(seq[3]["tool_calls"][0])
        tool["id"] = "q"
        seq[3]["tool_calls"].append(tool)
        seq.insert(5, dict(role="tool", id="q", error=False))
        data = self.exercise(db, ep, calls)
        bill = data["W"][0]["bill"]
        self.assertEqual((bill["count"], bill["repeated"]), (2, 1))
        self.assertEqual(data["W"][1]["cents"], 95)
        log = Counter()
        old_cost([("x", "a")], db, {"x": [ep]}, lambda: True, log)
        self.assertEqual(log, school([("a", "x", calls)], {"x": [ep]}, db, lambda: True))

    def test_changed_late(self):
        db, ep, calls = simple()
        other = deepcopy(db["products"]["p"])
        other["product_id"] = "q"
        db["products"]["q"] = other
        copy = deepcopy(db["orders"]["K"]["items"][0])
        copy.update(product_id="q", name="pencil", item_id="new")
        db["orders"]["K"]["items"].append(copy)
        early = self.exercise(db, ep, calls)
        ep["messages"][5]["content"] = "new blue"
        late = self.exercise(db, ep, calls)
        for route in "LW":
            self.assertEqual(early[route][0]["slots"], late[route][0]["slots"])
        self.assertNotEqual(early["A"][0]["slots"], late["A"][0]["slots"])

    def test_missing_candidate(self):
        db, ep, calls = simple()
        for item in db["products"]["p"]["variants"].values():
            item["available"] = False
        arms = self.exercise(db, ep, calls)
        self.assertEqual(arms["L"][0]["waits"], 0)
        self.assertEqual(arms["W"][0]["waits"], 1)
        self.assertEqual(arms["W"][0]["selected"], [])

    def test_withdraw(self):
        with client(self.path, defaultdict(Counter)) as pipe:
            version = pipe("fit", self.rights, self.table)
            withdraw(self.gate, self.rights, pipe, version)
        with self.assertRaises(PermissionError):
            self.actor.rpc(["screen", self.version, "L", "P11", 1])
