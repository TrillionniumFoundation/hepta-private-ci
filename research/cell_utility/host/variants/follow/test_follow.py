"""Fabricated data only. Each control has a fresh local conversation."""
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..access import PRESENT, SUPPORT
from ..model import Model, zero
from ..review import trained
from ..test_variants import Read, synthetic
from .permission import Waiting
from .policy import Flow
from .run import client, digest, evaluate, revoke
from .service import author, sandbox
from .verify import replay, windows


def toy(seq, method="R"):
    db, _ = synthetic()
    costs = Counter()
    env, more = sandbox(Read, db, "a", dict(messages=seq), lambda: True, costs)
    model = Model(dict(G=zero(), C=zero()))
    policy = Flow(model, method, env.fields)

    def handle(op, v, p, q):
        return policy.indexes if op == "open" else policy.event(p, q)

    proof, submitted, ready = author(env, method, 1, more, handle, digest)
    return proof, submitted, ready, costs


class TestFollow(unittest.TestCase):
    def test_arrival(self):
        _, seq = synthetic()
        before, proposals, usable, calls = toy(seq)
        self.assertEqual((usable, calls["orders"], calls["products"]), (1, 1, 1))
        # Second colour makes the strict criterion ambiguous.
        self.assertTrue(proposals["F0"][0])
        self.assertEqual(proposals["D"], proposals["F0"])
        self.assertFalse(proposals["F1"][0])
        self.assertTrue(proposals["F1t"][0])
        seq[-1]["content"] = "red"
        after, changed, _, log = toy(seq)
        self.assertEqual(before[1][0], after[1][0])
        self.assertEqual(proposals["F0"], changed["F0"])
        self.assertTrue(changed["F1"][0])
        self.assertEqual(log, calls)

    def test_fenced(self):
        _, seq = synthetic()
        for blocked in ("modify_pending_order_payment", "transfer_to_human_agents",
                        "modify_user_address", "return_delivered_order_items"):
            trial = seq[:3]+[dict(role="assistant", tool_calls=[dict(name="get_order_details"),
                                                              dict(name=blocked)])]+seq[4:]
            _, submitted, _, _ = toy(trial)
            self.assertTrue(submitted["R0"][0])
            for k in ("R1", "R2", "F1", "F1t"):
                self.assertEqual(submitted[k], (Counter(), 1, 1))

    def test_arrival_only(self):
        db, seq = synthetic()
        seq[0]["content"] = "swap marker"
        a, b, _, _ = toy(seq+[dict(role="user", content="red")])
        self.assertTrue(b["D"][0])
        self.assertEqual(b["D"][1], 1)
        self.assertFalse(b["Dt"][0])
        self.assertEqual(b["Dt"][1], 2)
        self.assertEqual(len(a[1]), 3)
        self.assertEqual(b["F2"], (Counter(), 2, 0))

    def test_recalculate(self):
        db, seq = synthetic()
        seq.insert(-1, dict(role="user", content="    "))
        seq.insert(-1, dict(role="assistant", content="blue red n o"))
        guess = trained(dict(G={}, C={}), "a")
        paths, scores, books = {}, {"N": [0]*8+[1, 0]}, {}
        for m in "MGR":
            actual, received, eligible, paid = toy(seq, m)
            records, expected = replay(windows(seq, db, "a", lambda: True), m, guess, [], True, Counter())
            self.assertEqual(actual, records)
            paths.update(received)
            scores.update(expected)
            books[m] = (paid, eligible)
        self.assertEqual(scores, evaluate([], db, books, paths))
        self.assertEqual(scores["F2"][-1], -6)
        self.assertEqual(scores["F1"][-1], -3)

    def test_no_candidate(self):
        _, seq = synthetic()
        records, decisions, eligible, _ = toy(seq[:1]+seq[3:])
        self.assertFalse(eligible)
        self.assertEqual(len(records[1]), 1)
        self.assertTrue(all(v == (Counter(), 0, 0) for v in decisions.values()))

    def test_no_new_product(self):
        db, seq = synthetic()
        env, _ = sandbox(Read, db, "a", dict(messages=seq), lambda: True, Counter())
        flow = Flow(Model(dict(G=zero())), "R", env.fields)
        data = [env.fields, env.read(flow.indexes)]
        flow.event(0, data)
        with self.assertRaises(ValueError):
            flow.event(1, [env.fields, []])
        with self.assertRaises(ValueError):
            flow.event(2, data)

    def test_permit(self):
        with TemporaryDirectory() as tmp, closing(Waiting(Path(tmp)/"db", True)) as gate:
            pair = gate.grant(PRESENT, approved=True)
            grants = {PRESENT: pair}
            with self.assertRaises(PermissionError):
                gate.check_wait(grants, PRESENT)
            gate.permit(pair, approved=True)
            db, seq = synthetic()
            permission = lambda: gate.check_wait(grants, PRESENT)
            env, turns = sandbox(Read, db, "a", dict(messages=seq), permission, Counter())
            env.read([0])
            gate.withdraw(pair)
            with self.assertRaises(PermissionError):
                next(turns)
            with self.assertRaises(PermissionError):
                env.finish([[0, 0]])

    def test_pipe_revoked(self):
        with TemporaryDirectory() as tmp, closing(Waiting(Path(tmp)/"db", True)) as gate:
            grants = {PRESENT: gate.grant(PRESENT, approved=True), "G": gate.grant(SUPPORT, approved=True)}
            gate.permit(grants[PRESENT], approved=True)
            with client(Path(tmp)/"db", defaultdict(Counter)) as api:
                ticket = api("fit", grants, {"G": zero()})
                revoke(gate, grants, api, ticket)
            gate.withdraw(grants["G"])
            self.assertIsNone(gate.host._store.db.execute("SELECT 1 FROM wait_scope").fetchone())
