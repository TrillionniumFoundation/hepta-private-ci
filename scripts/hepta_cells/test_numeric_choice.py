from itertools import product
from pathlib import Path
import tempfile
import unittest

from .component_types import Budget, CellError, Partition, digest
from .deterministic import ExactRetriever
from .lifecycle import CellOwner
from .numeric_choice import (
    DECISION_SCHEMA,
    MAX_MAGNITUDE,
    REQUEST_SCHEMA,
    IntervalChoiceCell,
    MeasurementDomain,
    MeasurementInterval,
    decide_interval_choice,
)


class NumericChoiceTests(unittest.TestCase):
    def setUp(self):
        self.domain = MeasurementDomain(digest("dataset"), "population", "persons", 1)
        self.cell = IntervalChoiceCell(self.domain, digest("bundle"))

    def request(self, *bounds, direction="higher"):
        return {
            "schema": REQUEST_SCHEMA,
            "direction": direction,
            "observations": [
                MeasurementInterval(name, lo, hi).record(self.domain)
                for name, lo, hi in bounds
            ],
        }

    def test_exact_matches_enumeration_and_order_reversal(self):
        intervals = [(lo, hi) for lo in range(-2, 3) for hi in range(lo, 3)]
        for (a, b), (c, d), direction in product(
            intervals, intervals, ("lower", "higher")
        ):
            req = self.request(("a", a, b), ("b", c, d), direction=direction)
            decision = decide_interval_choice(self.domain, req)
            possible = {
                "a" if (x <= y if direction == "lower" else x >= y) else "b"
                for x, y in product(range(a, b + 1), range(c, d + 1))
            }
            if len(possible) == 1:
                self.assertEqual(
                    (decision["action"], decision["object_id"]),
                    ("select", possible.pop()),
                )
            else:
                self.assertEqual(decision["action"], "read_exact")
                self.assertIn(decision["midpoint_fallback"], ("a", "b"))
            req["observations"].reverse()
            self.assertEqual(decide_interval_choice(self.domain, req), decision)

    def test_tight_large_integers_and_midpoint_never_round(self):
        top = MAX_MAGNITUDE
        r = self.request(("b", top - 1, top), ("a", top - 2, top))
        out = decide_interval_choice(self.domain, r)
        self.assertEqual(
            (out["action"], out["object_id"], out["midpoint_fallback"]),
            ("read_exact", "a", "b"),
        )
        exact = self.request(("a", top - 1, top - 1), ("b", top, top))
        self.assertEqual(decide_interval_choice(self.domain, exact)["object_id"], "b")

    def test_domain_identity_and_source_units_are_pinned(self):
        other = MeasurementDomain(
            self.domain.source_digest, "population", "thousands", 1000
        )
        for key, val in [
            ("source_digest", digest("another")),
            ("unit", "thousands"),
            ("scale", 1000),
            ("metric", "height"),
        ]:
            r = self.request(("a", 1, 1), ("b", 3, 5))
            r["observations"][1]["domain"][key] = val
            with self.assertRaises(CellError):
                decide_interval_choice(self.domain, r)
        self.assertNotEqual(
            self.cell.identity,
            IntervalChoiceCell(other, self.cell.bundle_digest).identity,
        )

    def test_malformed_records_reject_without_implicit_conversion(self):
        for replacement in [True, 1.0, "1", -(MAX_MAGNITUDE + 1)]:
            r = self.request(("a", 1, 1), ("b", 3, 5))
            r["observations"][0]["lower"] = replacement
            with self.assertRaises(CellError):
                decide_interval_choice(self.domain, r)
        for r in [
            self.request(("a", 1, 1), ("a", 3, 5)),
            self.request(("a", 1, 1), ("b", 3, 5), direction="auto"),
        ]:
            with self.assertRaises(CellError):
                decide_interval_choice(self.domain, r)
        with self.assertRaises(CellError):
            MeasurementInterval("a", 2, 1)

    def test_over_budget_decision_cannot_be_admitted_as_applied_state(self):
        part = Partition("principal", "agent", "bounded", "run")
        with tempfile.TemporaryDirectory() as folder:
            owner = CellOwner(Path(folder) / "bounded.sqlite")
            try:
                owner.create(part, self.cell, budget=Budget(max_work_units=1))
                r = owner.step(
                    part, self.cell, "over", self.request(("a", 4, 4), ("b", 0, 10))
                )
                self.assertEqual(
                    (r["status"], r["state_applied"]), ("budget_exceeded", False)
                )
                self.assertEqual(r["output"]["action"], "read_exact")
            finally:
                owner.close()

    def test_cold_committed_owner_receipt_and_separate_retrieval_permission(self):
        request = self.request(("a", 4, 4), ("b", 0, 10))
        partition = Partition("principal", "agent", "decision", "run")
        store = Partition("principal", "agent", "reader", "run")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.sqlite"
            owner = CellOwner(path)
            retriever = ExactRetriever({"a": 4, "b": 5}, digest("corpus"))
            try:
                owner.create(partition, self.cell)
                owner.create(store, retriever, retrieval_view={"keys": ["a"]})
                receipt = owner.step(partition, self.cell, "compare", request)
                self.assertEqual(
                    (
                        receipt["status"],
                        receipt["state_applied"],
                        receipt["output"]["schema"],
                    ),
                    ("committed", True, DECISION_SCHEMA),
                )
                self.assertEqual(receipt["output"]["object_id"], "b")
                refused = owner.step(
                    store, retriever, "read", {"key": receipt["output"]["object_id"]}
                )
                self.assertEqual(refused["output"], {"found": False, "value": None})
            finally:
                owner.close()
            reopened = CellOwner(path)
            try:
                self.assertEqual(
                    reopened.step(
                        partition,
                        IntervalChoiceCell(self.domain, self.cell.bundle_digest),
                        "compare",
                        request,
                    ),
                    receipt,
                )
                self.assertEqual(
                    reopened.step(
                        store,
                        ExactRetriever({"a": 4, "b": 5}, digest("corpus")),
                        "read",
                        {"key": "b"},
                    ),
                    refused,
                )
            finally:
                reopened.close()
