"""First integration of qualified HIA integer and point images into Session."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import unittest
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "point", "admission", "integer-parent", "integer-child",
                 "parent", "child", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    sys.path.insert(0, str(args.runtime.resolve(strict=True)))
    from tools.hcsn.program_cell_20261231.object_tasks.hia_integer import NativeIntegerCell
    from tools.hcsn.program_cell_20261231.object_tasks.hia_point import NativePointHead
    from tools.hcsn.program_cell_20261231.object_tasks.objects import Frame, Goal, Node
    from tools.hcsn.program_cell_20261231.object_tasks.policy import Model
    from tools.hcsn.program_cell_20261231.object_tasks.session import Outcome, Session
    expected = ("7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d",
                "5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c")
    raw = [args.parent.read_bytes(), args.child.read_bytes()]
    if tuple(hashlib.sha256(x).hexdigest() for x in raw) != expected:
        raise ValueError("original canonical model inputs changed")
    models = tuple(Model.loads(x) for x in raw)
    admission = json.loads(args.admission.read_text())
    trace = (args.output / "TRACE.jsonl").open("x")
    counters = {"program_calls": 0, "point_transport_calls": 0, "injected_point_returns": 0}
    instances = []

    def emit(kind, **record):
        trace.write(json.dumps({"kind": kind, **record}, sort_keys=True) + "\n")
        trace.flush()

    def point_head(index):
        return NativePointHead(args.point, models[index],
            expected_build_sha256=admission["build_sha256"],
            expected_artifact_sha256=admission["artifact_sha256"])

    def create(index=0, cap=2):
        integer = NativeIntegerCell((args.integer_parent, args.integer_child)[index])
        point = point_head(index)
        instances.append((integer, point))
        native = Session(models[index], Goal("button", "submit"), max_attempts=cap,
                         max_age_ns=100, program_backend=integer, point_backend=point)
        numeric = Session(models[index], native.goal, max_attempts=cap, max_age_ns=100)
        return native, numeric, integer, point

    def frame(revision=1, observed=10, nodes=None):
        if nodes is None:
            nodes = (Node("target", "button", "submit", (10, 20, 91, 93)),)
        return Frame(revision, observed, 128, 128, nodes)

    def projection(session):
        proposal = None if session.pending is None else asdict(session.pending)
        if proposal is not None:
            proposal.pop("session_id")
        return {"state": session.state, "output": session.output, "attempts": session.attempts,
                "pending": proposal, "last_revision": session.last_revision,
                "last_time": session.last_time,
                "last_frame": None if session.last_frame is None else asdict(session.last_frame)}

    class Cases(unittest.TestCase):
        def observe_both(self, native, numeric, observation, now):
            left, right = native.observe(observation, now_ns=now), numeric.observe(observation, now_ns=now)
            self.assertEqual(projection(native), projection(numeric))
            emit("observe", test=self.id(), native_session=native.session_id,
                 numeric_session=numeric.session_id, result=projection(native))
            return left, right

        def feedback_both(self, native, numeric, left, right, outcome, revision, now):
            for session, proposal in ((native, left), (numeric, right)):
                session.feedback(proposal, outcome, observed_revision=revision, now_ns=now)
            self.assertEqual(projection(native), projection(numeric))
            emit("feedback", test=self.id(), outcome=outcome.value, result=projection(native))

        def test_01_parent_verified(self):
            native, numeric, integer, point = create()
            observed = frame()
            left, right = self.observe_both(native, numeric, observed, 10)
            self.assertIs(native.revalidate(left, observed, now_ns=11), left)
            numeric.revalidate(right, observed, now_ns=11)
            self.feedback_both(native, numeric, left, right, Outcome.POSTCONDITION_OBSERVED, 2, 12)
            self.assertEqual((native.state, integer.calls, point.calls), ((0, 0, 1, 0), 3, 2))

        def test_02_child_recovery(self):
            native, numeric, integer, point = create(1)
            left, right = self.observe_both(native, numeric, frame(), 10)
            self.feedback_both(native, numeric, left, right, Outcome.NO_EFFECT_CONFIRMED, 2, 11)
            left, right = self.observe_both(native, numeric, frame(3, 12), 12)
            self.feedback_both(native, numeric, left, right, Outcome.POSTCONDITION_OBSERVED, 4, 13)
            self.assertEqual((native.state, native.attempts, integer.calls, point.calls),
                             ((0, 0, 1, 0), 2, 5, 4))

        def test_03_parent_stops(self):
            native, numeric, integer, point = create()
            left, right = self.observe_both(native, numeric, frame(), 10)
            self.feedback_both(native, numeric, left, right, Outcome.NO_EFFECT_CONFIRMED, 2, 11)
            self.assertEqual(self.observe_both(native, numeric, frame(3, 12), 12), (None, None))
            self.assertEqual((native.state, point.calls), ((0, 0, 0, 1), 2))

        def test_04_pending_no_second_point(self):
            native, numeric, integer, point = create(1)
            left, right = self.observe_both(native, numeric, frame(), 10)
            self.assertEqual(self.observe_both(native, numeric, frame(2, 11), 11), (None, None))
            self.assertIs(native.pending, left)
            self.assertEqual((native.attempts, point.calls), (1, 2))

        def test_05_uncertain_original_session_semantics(self):
            native, numeric, integer, point = create(1)
            left, right = self.observe_both(native, numeric, frame(), 10)
            self.feedback_both(native, numeric, left, right, Outcome.EFFECT_UNCERTAIN, 2, 11)
            self.assertEqual((native.state, native.pending, point.calls), ((0, 0, 0, 1), None, 2))

        def test_06_non_action_observations(self):
            native, numeric, integer, point = create()
            nodes = (Node("a", "button", "submit", (1, 1, 2, 2)),
                     Node("b", "button", "submit", (3, 3, 4, 4)))
            for observed, now in ((frame(nodes=()), 10), (frame(2, 11, nodes), 11), (frame(3, 12), 113)):
                self.assertEqual(self.observe_both(native, numeric, observed, now), (None, None))
            self.assertEqual(point.calls, 0)

        def test_07_invalid_observations_are_transactional(self):
            native, numeric, integer, point = create()
            observed = frame(nodes=())
            native.observe(observed, now_ns=10)
            before, counts = dict(native.__dict__), (integer.calls, point.calls)
            for changed, now in ((frame(2, 9), 9), (frame(), 10)):
                with self.assertRaises(ValueError):
                    native.observe(changed, now_ns=now)
                self.assertEqual(native.__dict__, before)
                self.assertEqual((integer.calls, point.calls), counts)

        def test_08_complete_model_binding_before_program(self):
            integer = NativeIntegerCell(args.integer_child)
            point = point_head(0)
            instances.append((integer, point))
            with self.assertRaises(ValueError):
                Session(models[1], Goal("button", "submit"), program_backend=integer, point_backend=point)
            self.assertEqual((integer.calls, point.calls), (0, 0))

        def test_09_point_backend_type_before_program(self):
            integer = NativeIntegerCell(args.integer_parent)
            point = point_head(0)
            instances.append((integer, point))
            with self.assertRaises(ValueError):
                Session(models[0], Goal("button", "submit"), program_backend=integer, point_backend=object())
            self.assertEqual((integer.calls, point.calls), (0, 0))

        def inject(self, second_axis):
            native, numeric, integer, point = create()
            before = dict(native.__dict__)
            original, calls = point.entry, []
            def entry(*values):
                if second_axis and not calls:
                    result = original(*values)
                    calls.append("actual_native")
                    return result
                calls.append("injected_return")
                counters["injected_point_returns"] += 1
                return 0xfffffffc if second_axis else (1 << 32) | 8
            try:
                with patch.object(point, "entry", side_effect=entry):
                    with self.assertRaises(ValueError):
                        native.observe(frame(), now_ns=10)
                self.assertEqual(native.__dict__, before)
                self.assertEqual(integer.calls, 2)
                self.assertEqual(point.calls, 2 if second_axis else 1)
            finally:
                emit("fault_injection", test=self.id(), calls=calls, snapshot=projection(native))

        def test_10_second_axis_refusal_leaves_frontier(self):
            self.inject(True)

        def test_11_nonzero_abi_high_word_leaves_frontier(self):
            self.inject(False)

    started = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
    counters.update(program_calls=sum(x.calls for x, _ in instances),
                    point_transport_calls=sum(x.calls for _, x in instances))
    counters["actual_point_ffi_returns"] = counters["point_transport_calls"] - counters["injected_point_returns"]
    report = {"tests": result.testsRun,
              "failures": [{"test": case.id(), "traceback": detail} for case, detail in result.failures],
              "errors": [{"test": case.id(), "traceback": detail} for case, detail in result.errors],
              "skipped": [{"test": case.id(), "reason": reason} for case, reason in result.skipped],
              "success": result.wasSuccessful(), "counts": counters,
              "seconds": time.monotonic()-started, "device_calls": 0, "gpu_used": False,
              "whole_foundation_hia_native": False, "workflow_integration": False}
    (args.output / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    trace.close()
    print(json.dumps(report, sort_keys=True))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
