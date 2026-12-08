"""Original-join fixtures only; no frozen cohort candidate is executed here."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .continual_software_io import (admit, candidate_attempt, draw_stage, reference, sample_indices, validate_stage)
from .event_memory_dev_io import write_record
from .model_protocol import canonical, digest
from .test_continual_software_policy import task
from .test_finite_event_contract import event


class ContinuedIOTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.public = task(47)
        self.plan = dict(protocol=dict(tasks=[dict(task_id="mechanical", public=self.public)]),
                         sources=dict(mechanical_fixture="a"*64), runtime=dict(mechanical_fixture=True), events={"mechanical": {}})
        for stage, law, count in (("probe", "iid_with_replacement", 2), ("full", "uniform_without_replacement", 8)):
            target = event(law)
            target["test_protocol"]["planned_check_count"] = count
            target["test_protocol"]["marginal"]["population_size"] = 8
            target["test_protocol"]["checker"]["public_specification_sha256"] = digest(self.public["candidates"][0]["view"]["specification"])
            self.plan["events"]["mechanical"][stage] = target
        self.plan_sha = digest(self.plan)

    def original(self, stage="probe"):
        with patch("experiments.verification_cell_verify1.continual_software_io.os.urandom", return_value=b"\x00"):
            attempt = draw_stage(self.plan, self.plan_sha, "mechanical", stage)
        attempt_path = self.root/(stage+"-attempt.json")
        attempt_sha = write_record(attempt_path, attempt)
        pins, results = [], []
        for i, candidate in enumerate(self.public["candidates"]):
            path = self.root/(stage+f"-{i}.json")
            checksum = write_record(path, candidate_attempt(attempt, attempt_sha, i))
            pins.append(dict(path=str(path), sha256=checksum))
            checks = [dict(kind="returned", input_sha256=digest(x), actual=dict(type="int", value=0),
                           expected=dict(type="int", value=reference(x[0], self.public["contract"]))) for x in attempt["inputs"]]
            results.append(dict(candidate_id=candidate["candidate_id"], candidate_attempt_sha256=checksum,
                                solve_attempts=len(checks), solve_returns=len(checks), checks=checks))
        child = dict(schema="hepta.continual-software-execution.v1", status="EXECUTED", pid=200,
            plan_sha256=self.plan_sha, stage_attempt_sha256=attempt_sha, task_id="mechanical", stage=stage,
            source_manifest_sha256=digest(self.plan["sources"]), runtime_semantics_sha256=digest(self.plan["runtime"]),
            candidate_stdout="", candidates=results, solve_attempts=2*len(attempt["inputs"]), solve_returns=2*len(attempt["inputs"]))
        envelope = dict(status="RETURNED", returncode=0, role="suite", plan_sha256=self.plan_sha,
                        attempt_sha256=attempt_sha, child_pid=200, parent_pid=100, stdout=canonical(child))
        return attempt, attempt_path, attempt_sha, pins, child, envelope

    def join(self, fixture, envelope=None, name="result"):
        _, path, checksum, pins, _, original = fixture
        result_path = self.root/(name+".json")
        result_sha = write_record(result_path, envelope if envelope is not None else original)
        return admit(self.plan, self.plan_sha, path, checksum, pins, result_path, result_sha)

    def test_joint_sampler_and_candidate_operations_are_distinct(self):
        probe = self.original()
        full = self.original("full")
        self.assertEqual(probe[0]["population_indices"], [0, 0])
        self.assertEqual(full[0]["population_indices"], list(range(8)))
        p, f = self.join(probe, name="p"), self.join(full, name="f")
        self.assertNotEqual(probe[3][0]["sha256"], probe[3][1]["sha256"])
        self.assertEqual([r["reported_solve_attempts"] for r in p["observations"]], [2, 2])
        self.assertEqual([r["reported_solve_attempts"] for r in f["observations"]], [8, 8])
        self.assertNotEqual(p["observations"][0]["receipt"]["event"], f["observations"][0]["receipt"]["event"])

    def test_draw_transcript_rejects_type_alias_extra_bytes_and_changed_order(self):
        original = self.original("full")[0]
        for field in ("type", "extra", "order"):
            value = deepcopy(original)
            if field == "type":
                value["inputs"][3] = [False]
            elif field == "extra":
                value["random_bytes"].append(0)
            else:
                value["inputs"].reverse()
            with self.assertRaises(ValueError):
                validate_stage(self.plan, self.plan_sha, value)
        values = iter([255, 254, 6, 0, 0, 0, 0, 0, 0, 0])
        result = sample_indices("full", lambda: next(values))
        self.assertEqual(sorted(result), list(range(8)))

    def test_expected_typed_actual_child_or_candidate_origin_tampering_is_unknown(self):
        fixture = self.original()
        for i, field in enumerate(("expected", "typed", "pid", "origin")):
            child, envelope = deepcopy(fixture[4]), deepcopy(fixture[5])
            if field == "expected":
                child["candidates"][0]["checks"][0]["expected"]["value"] += 1
            elif field == "typed":
                child["candidates"][0]["checks"][0]["actual"]["value"] = False
            elif field == "pid":
                child["pid"] = 100
            else:
                child["candidates"][0]["candidate_attempt_sha256"] = "0"*64
            envelope["stdout"] = canonical(child)
            joined = self.join(fixture, envelope, name=str(i))
            self.assertFalse(joined["admitted_complete_child"])
            self.assertIsNone(joined["reported_solve_attempts"])
            self.assertEqual([r["receipt"]["checks"] for r in joined["observations"]], [[], []])

    def test_timeout_retains_both_unknown_exposures_and_changed_origin_fails(self):
        fixture = self.original()
        envelope = dict(fixture[5], status="TIMEOUT", returncode=-9)
        joined = self.join(fixture, envelope)
        self.assertEqual(len(joined["observations"]), 2)
        self.assertTrue(all(r["unknown_reason"] for r in joined["observations"]))
        fixture[3].reverse()
        with self.assertRaises(ValueError):
            self.join(fixture, name="reordered")

    def test_independent_reference_uses_exact_public_integer_constraints(self):
        contract = dict(family="ceil_div", divisor=47)
        self.assertEqual([reference(x, contract) for x in [-48, -47, -1, 0, 1, 46, 47, 48]], [-1, -1, 0, 0, 1, 1, 1, 2])
        contract = dict(family="wrap_shift", divisor=47, offset=12)
        self.assertEqual([reference(x, contract) for x in [-13, -12, -11, 35, 36]], [46, 0, 1, 0, 1])


if __name__ == "__main__":
    unittest.main()
