"""One frozen nine-case native Workflow integration; no device or compiler."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time
import traceback
import unittest
from unittest.mock import patch

from workflow_case_support import Harness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "point", "admission", "integer-parent", "integer-child",
                 "parent", "child", "protocol", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    h = Harness(args)

    class Cases(unittest.TestCase):
        def setUp(self):
            self.before_counts = h.counts()
            h.emit("case_begin", test=self.id())

        def tearDown(self):
            counts = h.counts()
            h.emit("case_end", test=self.id(),
                   delta={key: counts[key]-self.before_counts[key] for key in counts})

        def same(self, native, numeric):
            self.assertEqual(h.projection(native), h.projection(numeric))

        def observe(self, native, numeric, frame, now):
            left = native.observe(frame, now_ns=now)
            right = numeric.observe(frame, now_ns=now)
            self.same(native, numeric)
            h.emit("observe", test=self.id(), snapshot=h.projection(native))
            return left, right

        def feedback(self, native, numeric, tickets, outcome, revision, now):
            for owner, ticket in zip((native, numeric), tickets):
                owner.feedback(ticket, outcome, observed_revision=revision, now_ns=now)
            self.same(native, numeric)
            h.emit("feedback", test=self.id(), outcome=outcome.value,
                   snapshot=h.projection(native))

        def test_01_parent_child_handoff(self):
            native, numeric, bindings = h.create()
            self.assertEqual(h.local_counts(bindings), [(1, 0), (0, 0)])
            frame = h.frame()
            tickets = self.observe(native, numeric, frame, 10)
            for owner, ticket in zip((native, numeric), tickets):
                self.assertIs(owner.revalidate(ticket, frame, now_ns=11), ticket)
            self.assertEqual(h.local_counts(bindings), [(2, 2), (0, 0)])
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 2, 12)
            s = native.snapshot()
            self.assertEqual((s.stage, s.used, s.remaining, s.attempt_cap, s.session_count), (1, 1, 1, 1, 2))
            self.assertEqual(h.local_counts(bindings), [(3, 2), (1, 0)])
            tickets = self.observe(native, numeric, h.frame(1, 3, 13), 13)
            self.assertEqual((tickets[0].ordinal, tickets[0].proposal.ordinal), (2, 1))
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 4, 14)
            s = native.snapshot()
            self.assertEqual((s.status, s.used, s.remaining, len(s.completed)), (h.Status.SUCCEEDED, 2, 0, 2))
            self.assertEqual(h.local_counts(bindings), [(3, 2), (3, 2)])

        def test_02_recovery_shared_budget_no_refill(self):
            native, numeric, bindings = h.create((1, 0), budget=3, caps=(3, 2))
            tickets = self.observe(native, numeric, h.frame(), 10)
            self.feedback(native, numeric, tickets, h.Outcome.NO_EFFECT_CONFIRMED, 2, 11)
            tickets = self.observe(native, numeric, h.frame(0, 3, 12), 12)
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 4, 13)
            s = native.snapshot()
            self.assertEqual((s.used, s.remaining, s.attempt_cap, s.completed[0].attempts), (2, 1, 1, 2))
            tickets = self.observe(native, numeric, h.frame(1, 5, 14), 14)
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 6, 15)
            s = native.snapshot()
            self.assertEqual((s.status, s.used, s.remaining), (h.Status.SUCCEEDED, 3, 0))
            self.assertEqual(h.local_counts(bindings), [(5, 4), (3, 2)])

        def test_03_infeasible_does_not_open_future(self):
            native, numeric, bindings = h.create(budget=1)
            self.same(native, numeric)
            s = native.snapshot()
            self.assertEqual((s.status, s.used, s.session_count, s.session_id),
                             (h.Status.BUDGET_INFEASIBLE, 0, 0, None))
            self.assertEqual(h.local_counts(bindings), [(0, 0), (0, 0)])
            native, numeric, bindings = h.create((1, 0), budget=2)
            tickets = self.observe(native, numeric, h.frame(), 10)
            self.feedback(native, numeric, tickets, h.Outcome.NO_EFFECT_CONFIRMED, 2, 11)
            s = native.snapshot()
            self.assertEqual((s.status, s.used, s.remaining, s.session_count),
                             (h.Status.BUDGET_INFEASIBLE, 1, 1, 1))
            for owner in (native, numeric):
                with self.assertRaises(h.Stopped):
                    owner.observe(h.frame(0, 3, 12), now_ns=12)
            self.assertEqual(h.local_counts(bindings), [(3, 2), (0, 0)])

        def test_04_future_binding_rejected_before_any_start(self):
            bindings = tuple(h.binding(index) for index in (0, 1))
            self.assertEqual(h.models[0].point_bytes, h.models[1].point_bytes)
            variants = (replace(bindings[1], point_backend=bindings[0].point_backend),
                        replace(bindings[1], program_backend=bindings[0].program_backend))
            for future in variants:
                with self.assertRaises(ValueError):
                    h.Workflow(h.plan(), total_attempts=2, start_ns=0, deadline_ns=1000,
                               pending_timeout_ns=100, stage_backends=(bindings[0], future))
                self.assertEqual(h.local_counts(bindings), [(0, 0), (0, 0)])
            h.emit("future_binding_rejections", test=self.id(), variants=2)

        def test_05_pending_uncertain_retains_original(self):
            native, numeric, bindings = h.create((1, 0), budget=3)
            first = h.frame()
            tickets = self.observe(native, numeric, first, 10)
            self.assertEqual(self.observe(native, numeric, h.frame(0, 2, 11), 11), (None, None))
            for owner, ticket in zip((native, numeric), tickets):
                self.assertIs(owner.snapshot().pending, ticket)
                before = owner.snapshot()
                with self.assertRaises(ValueError):
                    owner.revalidate(ticket, first, now_ns=11)
                self.assertEqual(owner.snapshot(), before)
            self.feedback(native, numeric, tickets, h.Outcome.EFFECT_UNCERTAIN, 3, 12)
            for owner, ticket in zip((native, numeric), tickets):
                s = owner.snapshot()
                self.assertEqual((s.status, s.used, s.state), (h.Status.UNRESOLVED, 1, (1, 1, 0, 0)))
                self.assertIs(s.pending, ticket)
                with self.assertRaises(h.Stopped):
                    owner.observe(h.frame(0, 4, 13), now_ns=13)
                self.assertEqual(owner.snapshot(), s)
                owner.poll(now_ns=13)
                self.assertIs(owner.snapshot().pending, ticket)
            self.same(native, numeric)
            self.assertEqual(h.local_counts(bindings), [(4, 2), (0, 0)])

        def test_06_pending_expiry_keeps_handle_without_point(self):
            for timeout, deadline, reason in ((10, 1000, "pending_deadline"), (100, 20, "workflow_deadline")):
                native, numeric, bindings = h.create(pending_timeout=timeout, deadline=deadline)
                tickets = self.observe(native, numeric, h.frame(), 10)
                for owner, ticket in zip((native, numeric), tickets):
                    s = owner.poll(now_ns=20)
                    self.assertEqual((s.status, s.reason, s.used), (h.Status.UNRESOLVED, reason, 1))
                    self.assertIs(s.pending, ticket)
                    with self.assertRaises(h.Stopped):
                        owner.feedback(ticket, h.Outcome.NO_EFFECT_CONFIRMED, observed_revision=2, now_ns=21)
                    self.assertEqual(owner.snapshot(), s)
                self.same(native, numeric)
                self.assertEqual(h.local_counts(bindings), [(2, 2), (0, 0)])
                h.emit("pending_expiry", test=self.id(), snapshot=h.projection(native))

        def test_07_invalid_clock_frame_before_ffi(self):
            native, numeric, bindings = h.create()
            self.assertEqual(self.observe(native, numeric, h.frame(empty=True), 10), (None, None))
            bad = ((h.frame(0, 2, 9), 9), (h.frame(), 10), (h.frame(0, 2, 12), 11), ("not-frame", 11))
            for frame, now in bad:
                for owner in (native, numeric):
                    before = owner.snapshot()
                    with self.assertRaises(ValueError):
                        owner.observe(frame, now_ns=now)
                    self.assertEqual(owner.snapshot(), before)
                self.assertEqual(h.local_counts(bindings), [(2, 0), (0, 0)])
            h.emit("invalid_observations", test=self.id(), rejected=len(bad), snapshot=h.projection(native))

        def test_08_second_axis_failure_keeps_snapshot_charges_calls(self):
            native, numeric, bindings = h.create()
            before = native.snapshot()
            point = bindings[0].point_backend
            original, calls = point.entry, []
            def entry(*args):
                if not calls:
                    value = original(*args)
                    calls.append("actual_native")
                    return value
                calls.append("injected_return")
                h.injected["point"] += 1
                return 0xfffffffc
            try:
                with patch.object(point, "entry", side_effect=entry):
                    with self.assertRaises(ValueError):
                        native.observe(h.frame(), now_ns=10)
                self.assertEqual(native.snapshot(), before)
                self.same(native, numeric)
                self.assertEqual(h.local_counts(bindings), [(2, 2), (0, 0)])
                self.assertEqual(calls, ["actual_native", "injected_return"])
            finally:
                h.emit("second_axis_fault", test=self.id(), calls=calls, snapshot=h.projection(native))

        def test_09_next_start_failure_keeps_pending_allows_retry(self):
            native, numeric, bindings = h.create()
            tickets = self.observe(native, numeric, h.frame(), 10)
            before = native.snapshot()
            future, calls = bindings[1].program_backend, []
            def reject_start(state, event):
                calls.append([int(state), int(event)])
                h.injected["program"] += 1
                return (1 << 64)-1
            with patch.object(future, "entry", side_effect=reject_start):
                with self.assertRaises(ValueError):
                    native.feedback(tickets[0], h.Outcome.POSTCONDITION_OBSERVED,
                                    observed_revision=2, now_ns=11)
            self.assertEqual(native.snapshot(), before)
            self.assertIs(native.snapshot().pending, tickets[0])
            self.assertEqual(native.snapshot().completed, ())
            self.assertEqual(h.local_counts(bindings), [(3, 2), (1, 0)])
            self.assertEqual(calls, [[0, 0]])
            h.emit("next_start_fault", test=self.id(), calls=calls, durable_receipt=False,
                   snapshot=h.projection(native))
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 2, 11)
            self.assertEqual((native.snapshot().stage, len(native.snapshot().completed)), (1, 1))
            self.assertEqual(h.local_counts(bindings), [(4, 2), (2, 0)])
            tickets = self.observe(native, numeric, h.frame(1, 3, 12), 12)
            self.feedback(native, numeric, tickets, h.Outcome.POSTCONDITION_OBSERVED, 4, 13)
            self.assertEqual(native.snapshot().status, h.Status.SUCCEEDED)
            self.assertEqual(h.local_counts(bindings), [(4, 2), (4, 2)])

    names = unittest.defaultTestLoader.getTestCaseNames(Cases)
    if names != h.protocol["case_names"]:
        raise ValueError("case catalog differs from frozen protocol")
    started = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
    counts = h.counts()
    counts_match = counts == h.protocol["expected_counts"]
    report = {"tests": result.testsRun, "case_names": names,
              "failures": [{"test": case.id(), "traceback": detail} for case, detail in result.failures],
              "errors": [{"test": case.id(), "traceback": detail} for case, detail in result.errors],
              "skipped": [{"test": case.id(), "reason": reason} for case, reason in result.skipped],
              "success": result.wasSuccessful() and counts_match,
              "counts": counts, "expected_counts": h.protocol["expected_counts"], "counts_match": counts_match,
              "seconds": time.monotonic()-started, "device_calls": 0, "gpu_used": False,
              "new_compilations": 0, "workflow_integration": True, "workflow_owner_python": True,
              "whole_foundation_hia_native": False, "cross_process_recovery": False}
    (args.output / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    h.trace.close()
    print(json.dumps(report, sort_keys=True))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
