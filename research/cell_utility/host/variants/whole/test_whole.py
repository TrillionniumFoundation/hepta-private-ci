"""Small invented fixtures. No reading of public episodes."""
from collections import Counter, defaultdict
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from ..access import PRESENT, SUPPORT
from ..test_variants import Read, synthetic
from .approval import Waiting
from .policy import ARMS, POLICIES, choose, pick
from .run import client, withdraw
from .service import combine, context, episode_rewards, evaluate, matrix, play, references, teach
from .stats import tally
from .verify import answer, display, quote, recover, samples
from .worker import Recipient


def example():
    db, seq = synthetic()
    seq[0]["content"] = "switch marker"
    seq[3]["tool_calls"][0]["id"] = "p"
    call = dict(name="modify_pending_order_items", arguments=dict(order_id="K", item_ids=["m"],
                                                                  new_item_ids=["o"]), id="a")
    seq.extend([dict(role="assistant", tool_calls=[call]), dict(role="tool", error=False, id="a")])
    return db, dict(messages=seq, reward_info=dict(reward=1)), [call]


def grant(gate):
    grants = {k: gate.grant(SUPPORT, approved=True) for k in "GC"}
    grants[PRESENT] = gate.grant(PRESENT, approved=True)
    for item in grants.values():
        gate.permit(item, approved=True)
    return grants


class TestWhole(unittest.TestCase):
    def test_all(self):
        db, ep, calls = example()
        truth, valid = references(db, calls)
        cell, menu = display(ep["messages"], db, "a", lambda: True, calls)
        row, profit = episode_rewards(Read, db, "a", ep, lambda: True, Counter())
        self.assertEqual(row, cell)
        self.assertEqual(profit, [menu[k][1]["cents"] for k in ARMS])
        self.assertEqual(menu["S11"][1]["cents"], 97)
        self.assertEqual(menu["U11"][1]["cents"], -3)
        with TemporaryDirectory() as tmp, closing(Waiting(Path(tmp)/"db", True)) as gate:
            grants = grant(gate)
            model = Recipient(Path(tmp)/"db")
            with closing(model.gate):
                terms = dict(G=matrix(), C=matrix())
                terms["G"][cell] = profit
                ticket = model.rpc(["fit", grants, terms])
                for label in POLICIES:
                    expected = quote(label, cell, terms)
                    self.assertEqual(choose(terms, label, cell), expected)
                    receipt, live = play(Read, db, "a", ep, lambda: gate.check_wait(grants, PRESENT),
                                         lambda *args: model.rpc(args), ticket, label, cell)
                    self.assertEqual([receipt, evaluate(live, truth, valid)], menu[expected])

    def test_no_query(self):
        db, ep, _ = example()
        cell = context(db, "a", ep, lambda: True)
        def stop(*args):
            self.assertEqual(args[0], "screen")
            return "N"
        def forbidden():
            raise AssertionError("unexpected lookup")
        proof, data = play(forbidden, db, "a", ep, lambda: True, stop, 1, "J", cell)
        self.assertEqual(proof[0], "N")
        self.assertEqual(sum(data[2:]), 0)
        ep["messages"] = ep["messages"][:1]
        self.assertEqual(context(db, "a", ep, lambda: True), -1)
        self.assertTrue(all(choose({}, k, -1) == "N" for k in POLICIES))

    def test_prefix_and_fence(self):
        db, ep, _ = example()
        original = ep["messages"]
        cell, all_paths = display(original, db, "a", lambda: True)
        del original[4]
        observed, fewer = display(original, db, "a", lambda: True)
        self.assertEqual(context(db, "a", ep, lambda: True), observed)
        self.assertEqual(cell, observed)
        for term in ARMS:
            if term.endswith("0"):
                self.assertEqual(all_paths[term], fewer[term])
            else:
                self.assertEqual(fewer[term][1]["cents"], -5)
        log = tally([fewer["S11"][1], all_paths["S11"][1], fewer["N"][1], fewer["R10"][1]])
        self.assertEqual((log["n"], log["waits"], log["arrived"], log["arrival_rate"]), (4, 2, 1, .5))
        self.assertIsNone(tally([fewer["N"][1]])["arrival_rate"])

    def test_exclusion(self):
        db, ep, calls = example()
        drop = deepcopy(ep)
        drop["reward_info"]["reward"] = 0
        cases = [("t", "a")]
        sources = {"G": {"t": [ep, ep, ep, drop]}, "C": {"t": [ep, drop, drop, drop]}}
        blocks = {k: teach(Read, db, cases, messages, lambda: True, Counter())
                  for k, messages in sources.items()}
        records = list(samples([("a", "t", calls)], sources, db, lambda: True))
        for uid in ("a", "b"):
            model = {key: combine(rows, uid) for key, rows in blocks.items()}
            self.assertEqual(model, recover(records, uid))
            self.assertEqual(model["G"], model["C"])
            self.assertEqual(model["G"] == matrix(), uid == "a")

    def test_rules(self):
        rng = Random(20473)
        for _ in range(300):
            rows = [[i, [1]+[rng.randrange(2) for _ in range(10)]] for i in range(rng.randrange(5))]
            choices = [[i, [[1]+[rng.randrange(2) for _ in range(10)] for _ in range(rng.randrange(5))]]
                       for i in reversed(range(len(rows)))]
            for k in "RFUSP":
                self.assertEqual(pick(k, rows, choices), answer(k, rows, choices))

    def test_tie_and_cell(self):
        blocks = {key: matrix() for key in "GC"}
        blocks["G"][0][0] = -2
        blocks["C"][0][0] = 2
        self.assertEqual(choose(blocks, "J", 0), "N")
        blocks["C"][0] = [30]*20
        self.assertEqual(choose(blocks, "J", 0), "F10")
        self.assertEqual(choose(blocks, "B", 2), "F10")
        self.assertEqual(choose(blocks, "J", 2), "N")
        self.assertEqual(choose(blocks, "C", 0), "R10")

    def test_pending_revoke(self):
        with TemporaryDirectory() as tmp, closing(Waiting(Path(tmp)/"db", True)) as gate:
            grants = grant(gate)
            with client(Path(tmp)/"db", defaultdict(Counter)) as pipe:
                ticket = pipe("fit", grants, {"C": matrix(), "G": matrix()})
                withdraw(gate, grants, pipe, ticket)

    def test_no_training_scope(self):
        with TemporaryDirectory() as tmp, closing(Waiting(Path(tmp)/"db", True)) as gate:
            grants = grant(gate)
            grants["C"] = gate.grant(SUPPORT, approved=True)
            with self.assertRaises(PermissionError):
                gate.check_wait(grants, PRESENT)

    def test_reach_requires_multiplicity(self):
        want = Counter({("a", "k", "n"): 2})
        row = (Counter(), [[("a", "k", "n")]], 1, 1, 0, 0)
        self.assertEqual(evaluate(row, want, True)["reachable"], 0)
        row[1].extend(row[1][:])
        self.assertEqual(evaluate(row, want, True)["reachable"], 1)
        self.assertEqual(evaluate(row, want, False)["reachable"], 0)
