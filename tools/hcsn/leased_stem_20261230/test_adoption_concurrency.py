"""Actual SQLite ordering; Evaluation values are transaction fixtures, not quality results."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import sqlite3
import tempfile
from threading import Barrier, Event
import time
import unittest
import numpy as np
from .model import Stem
from .owner import Evaluation, Owner

ARTIFACT_ROOT = None


def gate(old, new):
    return Evaluation(1., 0., 0., 1, "controlled-transaction-order-fixture-v1")


def changed_readout(base, shift):
    w = base.readout.copy()
    w[12, -1] += np.float32(shift)
    return base.replace_readout(w)


class TransactionFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Stem.direct("smoke", backend="numpy")

    def setUp(self):
        if ARTIFACT_ROOT is None:
            temporary = tempfile.TemporaryDirectory(prefix="owner-adoption-")
            self.addCleanup(temporary.cleanup)
            self.directory = Path(temporary.name)
        else:
            self.directory = Path(ARTIFACT_ROOT) / self.id().split(".")[-1]
            self.directory.mkdir(mode=0o700)
        self.path = self.directory / "owner.sqlite3"
        self.owner = Owner(self.path)
        for cell in ("parent", "other"):
            self.owner.register(cell, "stem", self.base)
            self.owner.begin(cell, cell+"-old")
        self.candidate = changed_readout(self.base, .01)
        self.evidence = {"quality_evaluation": False}

    def tearDown(self):
        self.owner.close()
        raw = (json.dumps(self.evidence, sort_keys=True, indent=2)+"\n").encode()
        with (self.directory/"OBSERVATION.json").open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())

    def candidate_absent(self):
        self.assertIsNone(self.owner.db.execute("SELECT id FROM models WHERE id=?", (self.candidate.identity,)).fetchone())

    def writer_control(self, expected_locked):
        ready, go, done = Event(), Event(), Event()
        observed = {}
        inputs = np.linspace(-.1, .1, 32)
        def writer():
            second = None
            try:
                second = Owner(self.path)
                second.db.execute("PRAGMA busy_timeout=100")
                ready.set()
                if not go.wait(5):
                    raise TimeoutError("evaluator did not enter")
                try:
                    observed["result"] = second.step("other-old", 0, inputs, elapsed=.25)
                except sqlite3.OperationalError as exc:
                    observed["error"] = str(exc)
                observed["completed_ns"] = time.monotonic_ns()
            except BaseException as exc:
                observed["unexpected"] = type(exc).__name__+": "+str(exc)
            finally:
                if second is not None:
                    second.close()
                ready.set()
                done.set()
        def evaluate(old, new):
            observed["in_transaction"] = self.owner.db.in_transaction
            observed["entered_ns"] = time.monotonic_ns()
            go.set()
            self.assertTrue(done.wait(5))
            self.assertNotIn("unexpected", observed)
            if expected_locked:
                self.assertIn("locked", observed.get("error", ""))
                self.assertNotIn("result", observed)
            else:
                self.assertNotIn("error", observed)
                self.assertEqual(observed["result"]["sequence"], 0)
                self.assertEqual(observed["result"]["model"], self.base.identity)
            observed["returning_ns"] = time.monotonic_ns()
            return gate(old, new)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(writer)
            self.assertTrue(ready.wait(5))
            self.assertNotIn("unexpected", observed)
            self.assertEqual(self.owner.adopt("parent", self.candidate, 0, evaluate), 1)
            future.result(timeout=5)
        self.assertEqual(observed["in_transaction"], expected_locked)
        self.assertLess(observed["entered_ns"], observed["completed_ns"])
        self.assertLess(observed["completed_ns"], observed["returning_ns"])
        self.evidence.update(observed)
        self.owner.close()
        self.owner = Owner(self.path)
        self.assertEqual(self.owner.active("parent")["model"], self.candidate.identity)
        self.assertEqual(self.owner.snapshot("other-old")[1].cursor, 0 if expected_locked else 1)
        if not expected_locked:
            self.assertEqual(self.owner.step("other-old", 0, inputs, elapsed=.25), observed["result"])
            self.owner.begin("parent", "parent-new")
            old = self.owner.step("parent-old", 0, inputs, elapsed=.25)
            new = self.owner.step("parent-new", 0, inputs, elapsed=.25)
            self.assertEqual((old["model"], new["model"]), (self.base.identity, self.candidate.identity))
            self.assertNotEqual(old["values"], new["values"])

    def parallel_evaluators(self, cells):
        candidates = [self.candidate, changed_readout(self.base, .02)]
        barrier, chronology = Barrier(2), []
        def worker(index):
            owner = Owner(self.path)
            try:
                def evaluate(old, new):
                    chronology.append({"event": "entered", "worker": index, "in_transaction": owner.db.in_transaction})
                    barrier.wait(timeout=5)
                    chronology.append({"event": "returning", "worker": index})
                    return gate(old, new)
                try:
                    epoch = owner.adopt(cells[index], candidates[index], 0, evaluate)
                    return {"kind": "accepted", "model": candidates[index].identity, "epoch": epoch}
                except ValueError as exc:
                    return {"kind": "rejected", "model": candidates[index].identity, "error": str(exc)}
            finally:
                owner.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, (0, 1)))
        entries = [x for x in chronology if x["event"] == "entered"]
        self.assertEqual(len(entries), 2)
        self.assertTrue(all(not x["in_transaction"] for x in entries))
        self.assertEqual([x["event"] for x in chronology[:2]], ["entered", "entered"])
        self.evidence.update(chronology=chronology, results=results, cells=list(cells))
        return results


class AdoptionConcurrencyTests(TransactionFixture):
    def test_evaluation_allows_other_cell_event_and_pinned_lease_reopen(self):
        self.writer_control(expected_locked=False)

    def test_same_parent_parallel_evaluators_publish_one_candidate(self):
        results = self.parallel_evaluators(("parent", "parent"))
        winners = [r for r in results if r["kind"] == "accepted"]
        losers = [r for r in results if r["kind"] == "rejected"]
        self.assertEqual((len(winners), len(losers)), (1, 1))
        self.assertIn("stale candidate", losers[0]["error"])
        self.assertEqual(self.owner.active("parent")["model"], winners[0]["model"])
        self.assertEqual(self.owner.active("parent")["epoch"], 1)
        self.assertIsNone(self.owner.db.execute("SELECT id FROM models WHERE id=?", (losers[0]["model"],)).fetchone())
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM lineage WHERE cell='parent'").fetchone()[0], 2)

    def test_different_cells_evaluate_in_parallel_and_both_publish(self):
        results = self.parallel_evaluators(("parent", "other"))
        self.assertEqual([r["kind"] for r in results], ["accepted", "accepted"])
        for cell, result in zip(("parent", "other"), results, strict=True):
            self.assertEqual(self.owner.active(cell), {"epoch": 1, "model": result["model"], "role": "stem"})

    def test_same_model_new_epoch_during_evaluation_rejects_aba(self):
        def evaluate(old, new):
            second = Owner(self.path)
            try:
                self.assertEqual(second.rollback("parent", 0, self.base.identity), 1)
            finally:
                second.close()
            return gate(old, new)
        with self.assertRaisesRegex(ValueError, "stale candidate"):
            self.owner.adopt("parent", self.candidate, 0, evaluate)
        self.assertEqual(self.owner.active("parent"), {"epoch": 1, "model": self.base.identity, "role": "stem"})
        self.candidate_absent()
        self.evidence.update(same_model=True, changed_epoch=1, candidate_rejected=True)

    def test_parent_revoked_during_evaluation_blocks_publication(self):
        def evaluate(old, new):
            second = Owner(self.path)
            try:
                second.revoke(self.base.identity)
            finally:
                second.close()
            return gate(old, new)
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.adopt("parent", self.candidate, 0, evaluate)
        self.assertEqual(self.owner.active("parent")["epoch"], 0)
        self.candidate_absent()
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.snapshot("parent-old")
        self.evidence.update(parent_revoked=True, unchanged_epoch=0, candidate_rejected=True)

    def test_existing_candidate_revoked_during_evaluation_is_not_revived(self):
        self.owner.register("candidate-storage", "stem", self.candidate)
        def evaluate(old, new):
            second = Owner(self.path)
            try:
                second.revoke(self.candidate.identity)
            finally:
                second.close()
            return gate(old, new)
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.adopt("parent", self.candidate, 0, evaluate)
        self.assertEqual(self.owner.active("parent")["epoch"], 0)
        self.assertEqual(self.owner.db.execute("SELECT revoked FROM models WHERE id=?", (self.candidate.identity,)).fetchone(), (1,))
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM lineage WHERE cell='parent'").fetchone()[0], 1)
        self.evidence.update(candidate_revocation_retained=True, candidate_not_republished=True)

    def test_evaluator_exception_leaves_no_candidate_and_other_cell_can_advance(self):
        calls = []
        def evaluate(old, new):
            calls.append(self.owner.db.in_transaction)
            raise RuntimeError("controlled evaluator failure")
        with self.assertRaisesRegex(RuntimeError, "controlled evaluator failure"):
            self.owner.adopt("parent", self.candidate, 0, evaluate)
        self.assertEqual(calls, [False])
        self.assertEqual(self.owner.active("parent")["epoch"], 0)
        self.candidate_absent()
        result = self.owner.step("other-old", 0, np.zeros(32), elapsed=.25)
        self.assertEqual(result["sequence"], 0)
        self.evidence.update(evaluator_calls=1, candidate_absent=True, other_cell_advanced=True)
