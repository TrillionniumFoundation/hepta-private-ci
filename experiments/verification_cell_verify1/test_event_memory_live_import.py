"""Replays old original bytes through mechanical envelopes; creates no labels."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

from .event_memory_live_import import apply_request, content_sha, current_identity, imported_source, strict_json
from .model_protocol import canonical, digest


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT/"qualification/cell-continuation-20261208/event-memory-dev-v1/execution-v1"
LEGACY = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"


def outer_source(source_id, body):
    outer = dict(schema="hepta.native-received-external-observation.v1", source_body=canonical(body),
                 reception_payload=canonical(dict(mechanical_fixture=True)), observer_evidence=dict(mechanical_fixture=True))
    raw = canonical(outer)
    return dict(source_id=source_id, body_utf8=raw, body_sha256=content_sha(raw.encode()))


def observation_source(slot):
    observation = json.loads((ORIGINAL/(slot+"-OBSERVATION.json")).read_bytes())
    row = observation["receipt"]
    body = dict(schema="hepta.external-finite-observation.import-source.v1", origin="content-bound-external-unanchored",
        native_execution_custody=False, independent_science_n=0, adoption_status="NO_ADOPTION",
        operation_sha256=row["operation_id"], event_sha256=digest(row["event"]), receipt_content_sha256=digest(row),
        suite_result="failure" if any(c["actual"] != c["expected"] for c in row["checks"]) else "no_observed_failure",
        original_plan=(ORIGINAL/"PLAN.json").read_text(),
        **{"original_"+name:(ORIGINAL/(slot+"-"+name.upper()+".json")).read_text() for name in ("attempt", "execution", "observation")})
    return outer_source("mechanical-source/"+slot, body)


def request(sources, operations=None, prior=None):
    return dict(schema="hepta.event-memory-live-import-request.v1", transaction_id="mechanical-test-not-native-authority",
        mode="identity", legacy_checkpoint_sha256=LEGACY, expected_source_identity=current_identity(), prior_checkpoint=prior,
        sources=sources, operations=operations or [dict(kind="observe", source_index=i) for i in range(len(sources))])


def apply(value):
    raw = canonical(value).encode()
    return apply_request(raw, content_sha(raw))


class ImportedCountTests(unittest.TestCase):
    def test_complete_source_bytes_preserve_historical_epoch_without_native_upgrade(self):
        item = imported_source(observation_source("M_A1"))
        self.assertEqual(item["manifest"]["historical_source_manifest_sha256"],
                         "116308edcf86f3dfcfc624a4719798f67912d082db4d2619035bc40c119a7c87")
        self.assertFalse(item["manifest"]["native_signatures_verified_by_child"])
        self.assertEqual(item["manifest"]["suite_result"], "failure")

    def test_modified_origin_actual_or_authority_is_rejected_after_outer_rehash(self):
        original = observation_source("M_A1")
        for changed in ("actual", "authority", "event"):
            outer = json.loads(original["body_utf8"])
            body = json.loads(outer["source_body"])
            if changed == "actual":
                observation = json.loads(body["original_observation"])
                observation["receipt"]["checks"][0]["actual"]["value"] = -2
                body["original_observation"] = canonical(observation)+"\n"
            elif changed == "authority":
                body["native_execution_custody"] = True
            else:
                body["event_sha256"] = "0"*64
            with self.assertRaises(ValueError):
                imported_source(outer_source("changed", body))
        wrong = dict(original, body_sha256="0"*64)
        with self.assertRaises(ValueError):
            imported_source(wrong)

    def test_duplicate_json_and_source_index_type_cannot_alias_valid_input(self):
        with self.assertRaises(ValueError):
            strict_json('{"x":1,"x":2}')
        value = request([observation_source("R_A1")], [dict(kind="observe", source_index=True)])
        with self.assertRaises(ValueError):
            apply(value)
        value["operations"] = [dict(kind="retract", source_index=0)]
        with self.assertRaises(ValueError):
            apply(value)

    def test_new_implementation_pin_and_complete_request_pin_are_required(self):
        value = request([observation_source("R_A1")])
        value["expected_source_identity"]["sources"]["event_memory_live_import.py"] = "0"*64
        with self.assertRaises(ValueError):
            apply(value)
        with self.assertRaises(ValueError):
            apply_request(canonical(value).encode(), "0"*64)

    def test_two_actual_stdin_children_update_withdraw_restore_and_deduplicate(self):
        sources = [observation_source(slot) for slot in ("R_A1", "M_A1", "M_A2", "M_B1", "M_C1")]
        sources.append(outer_source("mechanical-source/retract", dict(schema="hepta.external-event-memory-retraction.import-source.v1",
            origin="content-bound-external-unanchored", original_withdrawal=(ORIGINAL/"M_A1-WITHDRAWAL.json").read_text())))
        operations = [dict(kind="observe", source_index=i) for i in range(5)]+[dict(kind="retract", source_index=5)]
        value, records = request(sources, operations), []
        for index in (1, 2):
            raw = canonical(value).encode()
            started = time.perf_counter_ns()
            process = subprocess.run([sys.executable, "-m", "experiments.verification_cell_verify1.event_memory_live_import",
                "--request-sha256", content_sha(raw)], cwd=ROOT, input=raw, capture_output=True, timeout=20)
            elapsed = time.perf_counter_ns()-started
            self.assertEqual(process.returncode, 0, process.stdout.decode()+process.stderr.decode())
            result = json.loads(process.stdout)
            self.assertNotEqual(result["pid"], os.getpid())
            self.assertEqual(result["after"]["recorded_operations"], 5)
            self.assertEqual(len(result["after"]["withdrawn_operations"]), 1)
            self.assertEqual(sum(c["count"] for c in result["after"]["priors"].values()), 4)
            self.assertEqual(sum(c["exposure"] for c in result["after"]["priors"].values()), 5)
            self.assertEqual((result["executed_source_programs"], result["model_forwards"], result["independent_science_n"]), (0, 0, 0))
            records.append(dict(index=index, pid=result["pid"], wall_ns=elapsed, request_sha256=result["request_sha256"],
                response_sha256=content_sha(process.stdout), checkpoint_sha256=result["checkpoint_sha256"],
                child_cpu_ns_before_serialization=result["cpu_ns_before_serialization"], source_count=len(result["read_manifest"])))
            if index == 1:
                value = request([observation_source("M_A2")], prior=dict(utf8=result["checkpoint_utf8"], sha256=result["checkpoint_sha256"]))
            else:
                self.assertEqual(result["operations"][0]["status"], "IDEMPOTENT")
                self.assertEqual(records[0]["checkpoint_sha256"], records[1]["checkpoint_sha256"])
        self.assertNotEqual(records[0]["pid"], records[1]["pid"])
        print(canonical(dict(mechanical_stdin_children=records, native_source_owner_calls=0, native_signatures_verified=False,
                             additional_candidate_executions=0, independent_science_n=0)), flush=True)


if __name__ == "__main__":
    unittest.main()
