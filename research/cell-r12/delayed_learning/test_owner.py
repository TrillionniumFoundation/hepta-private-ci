"""Behavioral checks include independent recount, temporal interventions and crash rollback."""
import copy
import random
import concurrent.futures
import threading
import unittest

from owner import Owner
from replay import MODES, deliveries, window

FUNCTIONS = None
DIRECTORY = None


class Oracle:
    def __init__(self):
        self.calls = 0

    def choose(self, scores):
        self.calls += 1
        return max(range(6), key=lambda i: scores[i])

    def add(self, score, vote, label):
        self.calls += 1
        value = score + int(vote == label)
        if value > 4096:
            raise ValueError("capacity")
        return value


class OwnerTests(unittest.TestCase):
    def ops(self):
        from native import Operations
        return Operations(FUNCTIONS)

    def test_boundaries_and_first_tie(self):
        for score in (0, 1, 4095, 4096):
            for vote in (0, 1):
                for label in (0, 1):
                    want = score + int(vote == label)
                    self.assertEqual(FUNCTIONS["credit_add"](score, vote, label), want if want <= 4096 else -1)
        for index in range(6):
            values = [0] * index + [4096] * (6 - index)
            self.assertEqual(FUNCTIONS["choose6"](*values), index)

    def test_generation_idempotence_late_and_reopen(self):
        path = str(DIRECTORY / "owner.sqlite")
        owner = Owner(self.ops(), "source", 1, path)
        votes = (1, 0, 1, 0, 0, 1)
        self.assertEqual(owner.issue("source", 1, "a", 1, votes), (1, True))
        self.assertEqual(owner.receive("source", 1, "a", 40, 1), "late")
        before = owner.snapshot()
        for scope, generation in (("wrong", 1), ("source", 2)):
            with self.assertRaises(ValueError):
                owner.receive(scope, generation, "a", 41, 0)
        self.assertEqual(owner.receive("source", 1, "a", 42, 1), "duplicate")
        self.assertEqual(owner.receive("source", 1, "a", 43, 0), "conflict")
        with self.assertRaises(ValueError):
            owner.issue("source", 1, "a", 1, (0,) * 6)
        self.assertEqual(owner.snapshot(), before)
        owner.close()
        reopened = Owner(self.ops(), "source", 1, path)
        self.assertEqual(reopened.snapshot(), before)
        self.assertEqual(reopened.issue("source", 1, "a", 1, votes), (1, False))
        reopened.close()

    def test_native_failure_rolls_back_entire_receipt(self):
        owner = Owner(self.ops(), "rollback", 1)
        owner.issue("rollback", 1, "a", 1, (0, 1, 0, 1, 0, 1))
        good = owner.operations

        class Failure:
            count = 0
            def add(self, score, vote, label):
                self.count += 1
                if self.count == 3:
                    raise ValueError("simulated native update failure")
                return good.add(score, vote, label)

        owner.operations = Failure()
        with self.assertRaises(ValueError):
            owner.receive("rollback", 1, "a", 2, 1)
        self.assertEqual(owner.scores(), [0] * 6)
        self.assertEqual(owner.db.execute("SELECT count(*) FROM receipts").fetchone()[0], 0)
        owner.operations = good
        self.assertEqual(owner.receive("rollback", 1, "a", 2, 1), "applied")
        self.assertEqual(owner.scores(), [0, 1, 0, 1, 0, 1])
        owner.close()

    def test_concurrent_duplicate_receipts_linearize_once(self):
        path = str(DIRECTORY / "concurrent.sqlite")
        owner = Owner(self.ops(), "concurrent", 1, path)
        owner.issue("concurrent", 1, "a", 1, (0, 1, 0, 1, 0, 1))
        barrier = threading.Barrier(8)

        def receive(index):
            connection = Owner(self.ops(), "concurrent", 1, path)
            barrier.wait(timeout=10)
            result = connection.receive("concurrent", 1, "a", 2, 1)
            connection.close()
            return result

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(receive, range(8)))
        self.assertEqual(sorted(outcomes), ["applied"] + ["duplicate"] * 7)
        self.assertEqual(owner.scores(), [0, 1, 0, 1, 0, 1])
        owner.close()

    def test_source_withdrawal_rebuilds_descendants_without_rewriting_actions(self):
        owners, old, parent = [], [], None
        for generation in range(1, 4):
            owner = Owner(self.ops(), "lineage", generation, parent=parent)
            owners.append(owner)
            owner.issue("lineage", generation, "a", 1, (1, 0, 1, 0, 1, 0))
            owner.receive("lineage", generation, "a", 2, 1)
            parent = owner.snapshot()
            old.append(parent)
        actions = [list(o.db.execute("SELECT * FROM events")) for o in owners]
        owners[0].revoke("a", 3)
        parent = owners[0].snapshot()
        self.assertEqual(parent["scores"], [0] * 6)
        for index, owner in enumerate(owners[1:], 1):
            parent = owner.snapshot(parent)
            self.assertNotEqual(parent["digest"], old[index]["digest"])
            self.assertEqual(parent["scores"], [index, 0, index, 0, index, 0])
            self.assertEqual(owner.scores(), old[index]["scores"])
        self.assertEqual(actions, [list(o.db.execute("SELECT * FROM events")) for o in owners])
        self.assertEqual(owners[0].receive("lineage", 1, "a", 4, 1), "revoked")
        tampered = copy.deepcopy(old[0])
        tampered["scores"][0] += 1
        with self.assertRaises(ValueError):
            owners[1].snapshot(tampered)
        for owner in owners:
            owner.close()

    def test_unobserved_outcomes_cannot_change_emitted_prefix(self):
        rng = random.Random(1390)
        records = bytes(rng.randrange(256) for _ in range(36))
        for mode in MODES:
            native, actions = window(self.ops(), "causal", 1, 8, records, mode, keep_trace=True)
            reference, original = window(Oracle(), "causal", 1, 8, records, mode, keep_trace=True)
            self.assertEqual((native, actions), (reference, original))
            for cutoff in range(1, 37):
                changed = bytearray(records)
                for tick in range(1, len(records) + 1):
                    times = [tick + delay for delay, event in deliveries("causal", tick, mode)
                             if event == "truth"]
                    visible = tick < cutoff and times and min(times) <= cutoff
                    if not visible:
                        changed[tick - 1] ^= 128
                _, altered = window(self.ops(), "causal", 1, 8, bytes(changed), mode, keep_trace=True)
                self.assertEqual(actions[:cutoff], altered[:cutoff])


def run_tests(functions, directory):
    global FUNCTIONS, DIRECTORY
    FUNCTIONS, DIRECTORY = functions, directory
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(OwnerTests))
    if not result.wasSuccessful():
        raise RuntimeError("delayed learning behavioral checks failed")
    return dict(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                unseen_outcome_prefix_interventions=108, native_oracle_trajectories=3)
