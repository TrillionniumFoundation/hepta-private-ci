"""Due-boundary checks for the restored joint task; no fitting or policy golden.

Ten tests exercise the real state functions. Two use the original ContentAdapter
and real packet files. The adapter observer delegates every read unchanged.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import time
import traceback
import unittest

from . import joint_task as task
from .joint_inference_package import fixture_rows

OUTPUT = None
ADAPTER = None
ACTUAL = []
STARTED = None


def public():
    value = copy.deepcopy(fixture_rows()[0]["public"])
    value.update(id="joint-due-causal-fixture-v1", duration=[.25] * 6,
                 reliability=[.625, .875, .75, .75, .75, .75],
                 read_price=[.125] * 6, read_delay=[2] * 6,
                 latency_price=.0625, repair_price=.25)
    return value


def first_read(value):
    return task.successor(value, task.initial(value), 2)


class ObservedContent:
    """An observation wrapper around the original, actual FullHX adapter."""
    def __init__(self, inner):
        self.inner = inner
        self.attempts = []

    def read(self, path):
        event = {"path": str(path), "returned": False, "error": None}
        self.attempts.append(event)
        try:
            result = self.inner.read(path)
            event.update(returned=True, result=result)
            return result
        except Exception as error:
            event["error"] = {"type": type(error).__name__, "message": str(error)}
            raise


def actual_context(name):
    global ADAPTER
    folder = OUTPUT / name
    folder.mkdir(mode=0o700)
    value = public()
    record = {"case": name, "folder": str(folder), "attempts": [],
              "owner_receipts": [], "decoder_setup": None,
              "decoder_setup_attempted": ADAPTER is None, "decoder_setup_error": None}
    ACTUAL.append(record)
    try:
        if ADAPTER is None:
            ADAPTER = task.ContentAdapter()
    except Exception as error:
        record["decoder_setup_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    observer = ObservedContent(ADAPTER)
    record.update(attempts=observer.attempts, decoder_setup=ADAPTER.setup)
    return value, folder, observer, record


class DueTimeTests(unittest.TestCase):
    def test_01_request_does_not_complete_or_reveal(self):
        value = public()
        state = first_read(value)
        self.assertEqual(state["tick"], 1)
        self.assertEqual(state["budget"], 2)
        self.assertEqual(state["pending"], {"source_tick": 0, "due_tick": 2})
        self.assertEqual(state["history"], [])
        self.assertEqual(state["charges"], 9 / 64)
        self.assertEqual(state["last_symbol"], 0)

    def test_02_due_observation_uses_due_reliability(self):
        value = public()
        before = first_read(value)
        self.assertEqual(task.due_request(value, before, 1), 2)
        after = task.successor(value, before, 1, {"observation_tick": 2, "observation": 1})
        self.assertEqual(after["history"], [
            {"source_tick": 0, "observation_tick": 2, "observation": 1, "reliability": .875}])
        self.assertIsNone(after["pending"])
        self.assertEqual(after["charges"], 10 / 64)

    def test_03_request_time_completion_is_rejected(self):
        value = public()
        state = first_read(value)
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "current-at-due observation time mismatch"):
            task.successor(value, state, 1, {"observation_tick": 0, "observation": 1})
        self.assertEqual(state, before)

    def test_04_premature_completion_is_rejected(self):
        value = public()
        state = task.initial(value)
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "completion must occur exactly at a due boundary"):
            task.successor(value, state, 2, {"observation_tick": 1, "observation": 0})
        self.assertEqual(state, before)

    def test_05_missing_due_completion_is_rejected(self):
        value = public()
        state = first_read(value)
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "completion must occur exactly at a due boundary"):
            task.successor(value, state, 1)
        self.assertEqual(state, before)

    def test_06_failure_keeps_cost_and_requires_repair(self):
        value = public()
        failed = task.successor(value, first_read(value), 1,
                                {"observation_tick": 2, "failure": True})
        self.assertTrue(failed["broken"])
        self.assertFalse(task.legal(value, failed)[2])
        self.assertEqual(failed["history"], [])
        self.assertEqual(failed["budget"], 2)
        self.assertEqual(failed["charges"], 10 / 64)
        repaired = task.successor(value, failed, 3)
        self.assertFalse(repaired["broken"])
        self.assertEqual(repaired["tick"], 3)
        self.assertEqual(repaired["charges"], 27 / 64)
        self.assertTrue(task.legal(value, repaired)[2])

    def test_07_terminal_cancel_keeps_paid_prefix(self):
        value = public()
        before = first_read(value)
        for action, submitted in ((0, None), (4, 0), (5, 1)):
            with self.subTest(action=action):
                state = task.successor(value, before, action)
                self.assertTrue(state["terminal"])
                self.assertEqual(state["submitted"], submitted)
                self.assertIsNone(state["pending"])
                self.assertEqual(state["charges"], 9 / 64)
                self.assertEqual(state["tick"], 1)
                self.assertEqual(state["history"], [])
                self.assertEqual(task.legal(value, state), [False] * 6)
        self.assertEqual(before["pending"], {"source_tick": 0, "due_tick": 2})

    def test_08_evaluator_only_accepts_terminal_state(self):
        value = public()
        state = first_read(value)
        with self.assertRaisesRegex(ValueError, "terminal state"):
            task.evaluate_terminal(state, 1)
        terminal = task.successor(value, state, 5)
        before = copy.deepcopy(terminal)
        self.assertEqual(task.evaluate_terminal(terminal, 1)["utility"], 1 - 9 / 64)
        self.assertEqual(task.evaluate_terminal(terminal, 0)["utility"], -1 - 9 / 64)
        self.assertEqual(terminal, before)

    def test_09_history_features_use_observation_boundary(self):
        value = public()
        state = task.successor(value, first_read(value), 1,
                               {"observation_tick": 2, "observation": 1})
        expected = [0.] * 12
        expected[1], expected[7] = 1., .75
        self.assertEqual(task.history_features(state).tolist(), expected)
        self.assertEqual(len(task.public_features(value, state)), 43)

    def test_10_deadline_feasibility_uses_completion_time(self):
        value = public()
        state = task.initial(value)
        for _ in range(5):
            state = task.successor(value, state, 1)
        self.assertFalse(task.legal(value, state)[2])
        value["read_delay"][5] = 1
        self.assertTrue(task.legal(value, state)[2])
        self.assertEqual(task.due_request(value, state, 2), 6)
        after = task.successor(value, state, 2, {"observation_tick": 6, "observation": 0})
        self.assertEqual(after["charges"], 14 / 64)
        self.assertEqual(after["history"][0]["source_tick"], 5)
        self.assertEqual(after["history"][0]["observation_tick"], 6)
        self.assertFalse(task.legal(value, after)[1])
        self.assertFalse(task.legal(value, after)[2])

    def test_11_owner_reads_only_due_member(self):
        value, folder, observer, record = actual_context("actual_due_member")
        wrong = b"unread request-time packet is deliberately invalid JSON\n"
        due = (json.dumps(task.packet(1, 991801, 32), sort_keys=True,
                          separators=(",", ":"), allow_nan=False) + "\n").encode()
        for index, raw in ((0, wrong), (1, due)):
            (folder / value["packets"][index]).write_bytes(raw)
            value["packet_sha256"][index] = hashlib.sha256(raw).hexdigest()
        task.save(folder / "public.json", value)
        owner = task.Owner(value, folder, observer)
        record["owner_receipts"] = owner.receipts
        first = owner.step(2)
        self.assertEqual(observer.attempts, [])
        self.assertIsNone(first["source_opened"])
        self.assertEqual(owner.state["history"], [])
        second = owner.step(1)
        self.assertEqual(len(observer.attempts), 1)
        self.assertTrue(observer.attempts[0]["returned"])
        self.assertEqual(Path(observer.attempts[0]["path"]).name, value["packets"][1])
        self.assertEqual(second["source_opened"], 1)
        self.assertEqual(second["content"]["payload_sha256"], value["packet_sha256"][1])
        self.assertEqual(owner.state["history"][0]["observation"],
                         second["content"]["observation"])
        self.assertEqual(owner.state["history"][0]["observation_tick"], 2)
        self.assertEqual(owner.state["history"][0]["reliability"], .875)
        self.assertEqual(owner.state["charges"], 10 / 64)

    def test_12_owner_missing_due_is_charged_failure(self):
        value, folder, observer, record = actual_context("actual_missing_due")
        task.save(folder / "public.json", value)
        owner = task.Owner(value, folder, observer)
        record["owner_receipts"] = owner.receipts
        owner.step(2)
        self.assertEqual(observer.attempts, [])
        result = owner.step(1)
        self.assertEqual(len(observer.attempts), 1)
        self.assertFalse(observer.attempts[0]["returned"])
        self.assertEqual(observer.attempts[0]["error"]["type"], "FileNotFoundError")
        self.assertEqual(result["source_opened"], 1)
        self.assertEqual(result["completion"], {"failure": True, "observation_tick": 2})
        self.assertTrue(owner.state["broken"])
        self.assertEqual(owner.state["charges"], 10 / 64)
        self.assertEqual(owner.state["history"], [])
        owner.step(3)
        self.assertEqual(owner.state["charges"], 27 / 64)
        self.assertEqual(len(observer.attempts), 1)


def main():
    global OUTPUT, STARTED
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    OUTPUT = args.out.resolve()
    OUTPUT.mkdir(mode=0o700, parents=False, exist_ok=False)
    STARTED = time.monotonic()
    names = unittest.defaultTestLoader.getTestCaseNames(DueTimeTests)
    result = unittest.TestResult()
    first_error = None
    try:
        for name in names:
            if time.monotonic() - STARTED > 45:
                raise TimeoutError("due_time_work_deadline")
            DueTimeTests(name).run(result)
            if time.monotonic() - STARTED > 45:
                raise TimeoutError("due_time_work_deadline")
        if result.testsRun != 12 or not result.wasSuccessful():
            first_error = {"type": "TestFailure", "message": "fixed due-time cases failed"}
    except Exception as error:
        first_error = {"type": type(error).__name__, "message": str(error),
                       "traceback": traceback.format_exc()}
    report = {"schema": "hepta.joint-due-time-causality.v1",
              "expected_names": names, "testsRun": result.testsRun,
              "failures": [(str(t), detail) for t, detail in result.failures],
              "errors": [(str(t), detail) for t, detail in result.errors],
              "skipped": result.skipped, "first_error": first_error,
              "actual_reads": ACTUAL,
              "scope": "10 state tests + 2 real file/FullHX tests; no training or policy golden",
              "passed": first_error is None and result.testsRun == 12 and result.wasSuccessful(),
              "wall_before_result": time.monotonic() - STARTED}
    task.save(OUTPUT / "RESULT.json", report)
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
