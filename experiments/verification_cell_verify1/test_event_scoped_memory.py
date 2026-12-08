"""State fixtures index existing public true outputs; no new suite labels."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from .event_scoped_memory import EventScopedMemory
from .model_protocol import canonical, digest, file_sha
from .source_memory_domain.finite_event import unknown_finite_contract_v3
from .test_finite_event_contract import event


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT/"qualification/cell-continuation-20261208/public-semantic-v1"
RECORD_SHA = "368d4df07c51c44040131d30dcab751b52b2a6594a2b5dc19f3ac052f1450e71"
LEGACY_SHA = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"


def fixture(slot, indexes=(8,), n=1):
    if file_sha(ORIGINAL/"execution-v1/03-RESULT.json") != RECORD_SHA:
        raise ValueError("exact existing public output fixture required")
    if file_sha(ORIGINAL/"PROTOCOL.json") != "c654975724b9e13bb07236da2aa4ff1210879bc705fa7c72f6746dd9abf485c6":
        raise ValueError("exact original input/source fixture required")
    case = json.loads((ORIGINAL/"PROTOCOL.json").read_text())["cases"][3]
    original = json.loads((ORIGINAL/"execution-v1/03-RESULT.json").read_text())
    target = event()
    target["test_protocol"]["planned_check_count"] = n
    target["test_protocol"]["checker"]["public_specification_sha256"] = digest(case["public"]["specification"])
    operation = digest(dict(state_fixture_slot=slot, original_record_sha256=RECORD_SHA))
    checks = [dict(kind="returned", input_sha256=digest(case["inputs"][i]),
                   actual=dict(type="int", value=original["child"]["outputs"][i]["value"]),
                   expected=dict(type="int", value=original["expected"][i]["value"])) for i in indexes]
    return dict(schema="hepta.event-scoped-observation.v1", operation_id=operation, public=case["public"],
                event=target, source_group="public-state-fixture", split="train", checks=checks,
                origin=dict(attempt_sha256=operation, execution_receipt_sha256=RECORD_SHA))


def observe(memory, row):
    return memory.observe(row, digest(row))


class EventMemoryTests(unittest.TestCase):
    def test_event_cells_and_unknown_key_priors_are_separate(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        a, b = fixture("a"), fixture("b", (8, 9, 10, 17), 4)
        observe(memory, a)
        prior_a = memory.forecast(a["public"], a["event"])
        observe(memory, b)
        self.assertEqual(memory.forecast(a["public"], a["event"]), prior_a)
        self.assertEqual((prior_a["score"], memory.forecast(b["public"], b["event"])["score"]), (1/3, 2/3))
        unseen = dict(a["public"], source="def solve(x):\n    return x\n")
        self.assertEqual([memory.forecast(unseen, row["event"])["score"] for row in (a, b)], [1/3, 2/3])

    def test_same_program_new_operations_and_mixed_outcomes_are_not_conflicts(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        rows = [fixture("first"), fixture("later", (17,))]
        for row in rows:
            observe(memory, row)
        forecast = memory.forecast(rows[0]["public"], rows[0]["event"])
        self.assertEqual((forecast["content_bound_suites"], forecast["failure_suites"], forecast["empirical_mixture"]), (2, 1, True))
        self.assertEqual(memory.snapshot()["derived"]["conflicted_operations"], [])
        self.assertEqual(observe(memory, rows[0]), "IDEMPOTENT")
        self.assertEqual(memory.forecast(rows[0]["public"], rows[0]["event"]), forecast)

    def test_conflicting_same_operation_is_retained_quarantined_and_never_overwritten(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        a, contradictory = fixture("same"), fixture("same", (17,))
        observe(memory, a)
        self.assertEqual(observe(memory, contradictory), "CONFLICT_QUARANTINED")
        self.assertEqual(observe(memory, a), "IDEMPOTENT")
        frozen = memory.snapshot()
        self.assertEqual(len(frozen["journal"]), 2)
        self.assertEqual(frozen["derived"]["conflicted_operations"], [a["operation_id"]])
        self.assertEqual(memory.forecast(a["public"], a["event"])["event_prior_suites"], 0)
        self.assertEqual(EventScopedMemory.restore(frozen).snapshot(), frozen)

    def test_withdrawal_recomputes_all_state_and_keeps_unrelated_event(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        good, bad, other = fixture("good"), fixture("bad", (17,)), fixture("other", (17,), 4)
        for row in (good, bad, other):
            observe(memory, row)
        unrelated = memory.forecast(other["public"], other["event"])
        memory.retract(bad["operation_id"], "withdraw fixture receipt", "a"*64)
        result = memory.forecast(good["public"], good["event"])
        self.assertEqual((result["content_bound_suites"], result["failure_suites"], result["event_prior_suites"]), (1, 0, 1))
        self.assertEqual(memory.forecast(other["public"], other["event"]), unrelated)
        restored = EventScopedMemory.restore(memory.snapshot())
        self.assertEqual(restored.snapshot(), memory.snapshot())
        self.assertEqual(observe(restored, bad), "IDEMPOTENT")
        self.assertEqual(restored.forecast(good["public"], good["event"]), result)

    def test_counterfactual_and_snapshot_copies_do_not_change_observed_state(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        row = fixture("counterfactual")
        observe(memory, row)
        before = memory.snapshot()
        result = memory.counterfactual(row["public"], row["event"], "failure")
        self.assertEqual((result["hypothetical_score"], result["additional_observed_credit"]), (0.5, 0))
        self.assertEqual(memory.snapshot(), before)
        before["journal"][0]["receipt"]["checks"][0]["actual"]["value"] = -999
        self.assertNotEqual(memory.snapshot(), before)
        with self.assertRaises(ValueError):
            EventScopedMemory.restore(before)

    def test_raw_boolean_type_confusion_wrong_hash_or_spec_cannot_be_credit(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        for change in ("boolean_label", "untyped", "spec"):
            row = fixture(change)
            if change == "boolean_label":
                row["goal_error"] = False
            elif change == "untyped":
                row["checks"][0]["actual"] = True
            else:
                row["public"]["specification"] += " changed"
            with self.assertRaises(ValueError):
                observe(memory, row)
        with self.assertRaises(ValueError):
            memory.observe(fixture("wrong_hash"), "b"*64)
        row = fixture("typed")
        row["checks"][0].update(actual=dict(type="bool", value=True), expected=dict(type="int", value=1))
        observe(memory, row)
        self.assertEqual(memory.forecast(row["public"], row["event"])["failure_suites"], 1)
        empty = fixture("unobserved", ())
        observe(memory, empty)
        self.assertEqual(memory.forecast(row["public"], row["event"])["content_bound_suites"], 1)

    def test_legacy_and_old_calibration_remain_outside_new_events(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        old = ROOT/"qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen/CHECKPOINT.json"
        self.assertEqual(file_sha(old), LEGACY_SHA)
        self.assertEqual(memory.snapshot()["legacy_namespace"],
            dict(checkpoint_sha256=LEGACY_SHA, event_status="UNBOUND", copied_labels=0, calibration_reused=False))
        row = fixture("legacy")
        with self.assertRaises(ValueError):
            memory.forecast(row["public"], unknown_finite_contract_v3())
        self.assertIsNone(memory.forecast(row["public"], row["event"])["qualified_risk"])

    def test_unknown_conflict_and_withdrawal_remain_in_exposure_denominators(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        rows = [fixture("resolved"), fixture("unknown", ()), fixture("conflict"), fixture("withdraw")]
        for row in rows:
            observe(memory, row)
        observe(memory, fixture("conflict", (17,)))
        memory.retract(rows[-1]["operation_id"], "planned withdrawal", "d"*64)
        result = memory.forecast(rows[0]["public"], rows[0]["event"])
        self.assertEqual([result[key] for key in
            ("exposure_suites", "content_bound_suites", "unknown_suites", "conflicted_suites", "withdrawn_suites")],
            [4, 1, 1, 1, 1])
        self.assertEqual([result[key] for key in
            ("event_exposure_suites", "event_prior_suites", "event_unknown_suites", "event_conflicted_suites", "event_withdrawn_suites")],
            [4, 1, 1, 1, 1])
        self.assertEqual(EventScopedMemory.restore(memory.snapshot()).forecast(rows[0]["public"], rows[0]["event"]), result)

    def test_save_and_actual_cold_process_retain_withdrawn_state(self):
        memory = EventScopedMemory("identity", LEGACY_SHA)
        good, bad = fixture("cold-good"), fixture("cold-bad", (17,))
        observe(memory, good)
        observe(memory, bad)
        memory.retract(bad["operation_id"], "cold withdrawal fixture", "c"*64)
        with tempfile.TemporaryDirectory() as folder:
            checkpoint, request = Path(folder)/"CHECKPOINT.json", Path(folder)/"REQUEST.json"
            checksum = memory.save(checkpoint)
            request.write_text(canonical(dict(public=good["public"], event=good["event"]))+"\n")
            began = time.perf_counter_ns()
            process = subprocess.run([sys.executable, "-m", "experiments.verification_cell_verify1.event_scoped_memory",
                "--checkpoint", str(checkpoint), "--expected-sha", checksum, "--request", str(request)],
                cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(process.stdout)
            self.assertEqual(result["forecast"], memory.forecast(good["public"], good["event"]))
            self.assertEqual(result["restored_snapshot_sha256"], digest(memory.snapshot()))
            print("COLD_FIXTURE_RECEIPT "+canonical(dict(result=result, wall_ns=time.perf_counter_ns()-began,
                returncode=process.returncode, stderr=process.stderr, actual_program_executions=0)))
            checkpoint.write_text(checkpoint.read_text()+" ")
            with self.assertRaises(ValueError):
                EventScopedMemory.load(checkpoint, checksum)


if __name__ == "__main__":
    unittest.main()
