"""Focused independent residual/enclosure checks; no native execution."""
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from . import state_router as router
from . import state_router_reference as reference
from .native_renewal import Q, exception_record
from .qualify_edit_admission import plain
from .state_router_session import HybridContract, INITIAL


class CaptureJournal:
    def __init__(self):
        self.records = []

    def append(self, kind, payload):
        self.records.append(dict(kind=kind, payload=plain(payload)))


class HybridReferenceTests(unittest.TestCase):
    def setUp(self):
        self.journal = CaptureJournal()
        self.book = reference.EndpointBook(HybridContract("serial").base, self.journal)
        self.evidence = dict(test=self._testMethodName, native_FFI_calls=0,
            scope="development_continuous_residual_fixture", registered_main_runs_executed=0)

    def tearDown(self):
        self.evidence.update(book=self.book.snapshot(), records=self.journal.records)
        destination = os.environ.get("HEPTA_HYBRID_REFERENCE_CASES")
        if destination:
            path = Path(destination)/self._testMethodName
            path.mkdir(parents=True, exist_ok=False)
            with (path/"CASE.json").open("x") as handle:
                json.dump(plain(self.evidence), handle, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

    def test_actual_two_endpoints_and_finite_time_enclosures(self):
        boxes = self.book.build()
        self.assertEqual(self.book.metrics["picard_full_map_attempts"], 256)
        self.assertEqual(self.book.metrics["picard_full_map_returned"], 256)
        self.assertEqual(self.book.metrics["local_evaluations_in_returned_picard_outputs"], 1024)
        self.assertEqual(self.book.metrics["residual_block_attempts"], 8)
        self.assertEqual(self.book.metrics["probabilities_in_returned_residual_blocks"], 8)
        self.assertEqual(len(self.journal.records), 532)
        self.assertNotEqual(boxes[0].parameters_identity, boxes[1].parameters_identity)
        outcomes = []
        for (name, parameters), box in zip(self.book.endpoints, boxes):
            self.assertIs(self.book.get(parameters), box)
            self.assertEqual(box.endpoint, name)
            self.assertLessEqual(box.radius, reference.MAX_RADIUS)
            self.assertEqual(box.steps, 128)
            for scheduler in ("serial", "atomic_batch"):
                contract = HybridContract(scheduler)
                envelope = reference.finite_envelope(contract)
                initial = reference.tracking_interval(INITIAL, box, envelope, 0)
                terminal = reference.tracking_interval(box.center_words, box, envelope,
                                                       contract.transitions, terminal=True)
                self.assertTrue(initial["interval_readback_consistent"])
                self.assertFalse(initial["observed_exact_error"])
                self.assertLessEqual(envelope[-1], F(1, 16))
                self.assertTrue(terminal["terminal_target_pass"])
                self.assertEqual(terminal["error_upper"], box.radius)
                failing = reference.tracking_interval((0,)*8, box, envelope,
                                                       contract.transitions, terminal=True)
                self.assertFalse(failing["terminal_target_pass"])
                self.assertFalse(failing["interval_readback_consistent"])
                outcomes.append(dict(scheduler=scheduler, endpoint=name, initial=initial,
                                     terminal=terminal, rejected_terminal=failing, envelope=envelope))
            with self.assertRaisesRegex(ArithmeticError, "fixed_point_box"):
                reference.tracking_interval(INITIAL, replace(box, radius=-box.radius), envelope, 0)
            with self.assertRaisesRegex(ArithmeticError, "residual_consistency"):
                reference.tracking_interval(INITIAL, replace(box, residual_upper=box.residual_upper+1),
                                            envelope, 0)
        self.evidence["enclosures"] = outcomes
        with self.assertRaisesRegex(ArithmeticError, "single_use"):
            self.book.build()
        row = self.book.endpoints[0][1].rows[0]
        unknown = replace(self.book.endpoints[0][1], rows=(
            replace(row, biases=(F(1, 512), F(0))),)+self.book.endpoints[0][1].rows[1:])
        with self.assertRaisesRegex(ArithmeticError, "unregistered"):
            self.book.get(unknown)

    def test_wide_real_residual_is_retained_and_refused_without_extra_iterations(self):
        parameters = self.book.endpoints[0][1]
        with self.assertRaisesRegex(ArithmeticError, "radius_exceeds_registered") as caught:
            reference.residual_box(parameters, (Q//2,)*8, "unconverged_midpoint", 0,
                                   self.journal, self.book.metrics)
        self.evidence["expected_failure"] = exception_record(caught.exception)
        self.assertEqual(self.book.metrics["picard_full_map_attempts"], 0)
        self.assertEqual(self.book.metrics["local_evaluations_in_returned_picard_outputs"], 0)
        self.assertEqual(self.book.metrics["residual_blocks_returned"], 4)
        self.assertEqual(self.journal.records[-1]["kind"], "fixed_point_enclosure")
        self.assertGreater(F(self.journal.records[-1]["payload"]["radius"]), reference.MAX_RADIUS)
        self.assertEqual(self.journal.records[-1]["payload"]["steps"], 0)

    def test_interrupted_picard_accounting_keeps_unknown_internal_work(self):
        def interrupted(*unused):
            raise RuntimeError("fixture_interrupted_full_map_internal_count_unknown")
        with patch.object(router, "evaluate", interrupted):
            with self.assertRaisesRegex(RuntimeError, "internal_count_unknown") as caught:
                self.book.build()
        self.evidence["expected_failure"] = exception_record(caught.exception)
        snapshot = self.book.snapshot()
        self.assertEqual(snapshot["metrics"]["picard_full_map_attempts"], 1)
        self.assertEqual(snapshot["metrics"]["picard_full_map_returned"], 0)
        self.assertEqual(snapshot["metrics"]["local_evaluations_in_returned_picard_outputs"], 0)
        self.assertIsNone(snapshot["uncompleted_local_evaluations"])
        self.assertEqual(snapshot["completed_endpoints"], 0)


if __name__ == "__main__":
    unittest.main()
