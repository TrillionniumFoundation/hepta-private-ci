"""Post-hoc capability evaluator must fail closed; these fixtures are NOT science."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from capability_gate import EvidenceError, evaluate_capabilities

METHODS = ("base", "static_cells", "learned_router", "best_of_n", "mean_only",
           "risk_actor_critic", "ndu", "ablate_covariance", "ablate_fixed_weights",
           "ablate_crossmodal", "ablate_missing_modality", "ablate_shuffled_pair")


def make_fixtures():
    entries = []
    for n in range(2):
        for method in METHODS:
            entries.append({"task_id": f"t{n}", "method": method, "seed": 23,
                            "actual_wall_seconds": 2.0, "raw_text": "pred", "boxes": [[0.1,0.1,0.2,0.2]],
                            "trajectory": {"actions": [2, 4]},
                            "score": {"source_id": f"source{n}", "quality": 0.8,
                                      "wall_seconds": 2.0, "coverage": 1.0, "severe": 0.0}})
    report = {"schema": "hepta.ndu-grounded-evaluation.v1", "required_methods": list(METHODS),
              "alpha": 0.9, "engineering_pass": True, "experiment_pass": False,
              "selection": {"chosen_risk_weight": 0.0}, "empirical_frontier": ["base:wall_seconds:10.0"],
              "points": [{"method": name, "point_id": f"{name}:wall_seconds:10.0", "episodes": 2,
                          "source_groups": 2, "quality": 0.8, "wall_seconds": 2.0,
                          "coverage": 1.0, "severe": 0.0, "cvar": 0.2} for name in METHODS]}
    protocol = {"schema": "hepta.ndu-grounded-protocol.v1", "task": {
        "independent_free_text_generation": False, "learned_pixel_generation": False},
        "training": {"ndu": {"state_representation_complete": False, "continuous_FBSDE_solved": False}}}
    return report, protocol, entries


class CapabilityTests(unittest.TestCase):
    def test_unmodified_negative_pilot_cannot_be_promoted(self):
        r, p, e = make_fixtures()
        result = evaluate_capabilities(r, p, e)
        self.assertFalse(result["all_scientific_gates_closed"])
        self.assertEqual(result["gates"]["frozen_v1_ledger_consistency"]["status"], "pass")
        self.assertEqual(result["gates"]["actual_control_horizon"]["facts"]["decisions_histogram"], {2: 2})
        self.assertEqual(result["gates"]["repeated_decoding_seeds_and_power"]["status"], "open")
        self.assertEqual(result["gates"]["confirmatory_frontier_advantage"]["status"], "open")

    def test_disagreement_between_report_and_journal_fails_closed(self):
        r, p, e = make_fixtures()
        for field in ("quality", "severe", "coverage", "cvar", "wall_seconds", "source_groups", "episodes"):
            with self.subTest(field=field):
                bad = copy.deepcopy(r)
                bad["points"][0][field] += 0.01
                with self.assertRaisesRegex(EvidenceError, "aggregate/journal mismatch"):
                    evaluate_capabilities(bad, p, e)

    def test_altered_journal_fails_closed(self):
        r, p, e = make_fixtures()
        bad = copy.deepcopy(e)
        bad[0]["actual_wall_seconds"] += 0.1
        with self.assertRaisesRegex(EvidenceError, "measured wall differ"):
            evaluate_capabilities(r, p, bad)
        with self.assertRaisesRegex(EvidenceError, "lacks at least one planned method"):
            evaluate_capabilities(r, p, e[:-1])

    def test_changed_report_does_not_prove_covariance(self):
        r, p, e = make_fixtures()
        r["selection"]["chosen_risk_weight"] = 0.5
        for item in e:
            if item["method"] == "ndu":
                item["raw_text"] = "other"
        result = evaluate_capabilities(r, p, e)
        self.assertEqual(result["gates"]["covariance_causal_identification"]["status"], "open")

    def test_corrupt_provenance_no_silent_pass(self):
        r, p, e = make_fixtures()
        p["task"]["independent_free_text_generation"] = True
        p["task"]["learned_pixel_generation"] = True
        # V1 protocol flags alone are insufficient to prove actual independent generators.
        result = evaluate_capabilities(r, p, e)
        self.assertNotEqual(result["gates"]["independent_text_and_pixel_generation"]["status"], "pass")

    def test_different_tasks_same_original_source_rejected(self):
        r, p, e = make_fixtures()
        for row in e:
            if row["task_id"] == "t1":
                row["score"]["source_id"] = "source0"
        with self.assertRaisesRegex(EvidenceError, "shares an original source"):
            evaluate_capabilities(r, p, e)

    def test_empty_missing_and_duplicate_rows_rejected(self):
        r,p,e = make_fixtures()
        for bad in ([], [dict(e[0])] * 2):
            with self.subTest(bad_len=len(bad)), self.assertRaises(EvidenceError):
                evaluate_capabilities(r,p,bad)

    def test_invalid_bundle_writes_explicit_blocker_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            out=root / "receipt.json"
            proc=subprocess.run([sys.executable,str(Path(__file__).parent / "capability_gate.py"),
                                 "--bundle-root", str(root), "--output", str(out)],
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,2)
            result=json.loads(out.read_text())
            self.assertFalse(result["all_scientific_gates_closed"])
            self.assertEqual(result["status"],"invalid_evidence")



    def test_nonfinite_or_boolean_aggregate_metrics_are_rejected(self):
        for field in ("episodes", "source_groups", "quality", "wall_seconds",
                      "coverage", "severe", "cvar"):
            for invalid in (float("nan"), float("inf"), -float("inf"), True, 10 ** 400):
                with self.subTest(field=field, invalid=str(invalid)[:20]):
                    report, protocol, episodes = make_fixtures()
                    report["points"][0][field] = invalid
                    with self.assertRaisesRegex(EvidenceError, "aggregate/journal mismatch"):
                        evaluate_capabilities(report, protocol, episodes)

    def test_zero_baseline_time_is_an_evidence_error(self):
        report, protocol, episodes = make_fixtures()
        for point in report["points"]:
            point["wall_seconds"] = 0
        for row in episodes:
            row["score"]["wall_seconds"] = 0
            row["actual_wall_seconds"] = 0
        with self.assertRaisesRegex(EvidenceError, "baseline measured wall time"):
            evaluate_capabilities(report, protocol, episodes)

    def test_malformed_shapes_never_become_ledger_success(self):
        for case in ("report", "protocol", "methods", "point", "score", "trajectory",
                     "actions", "seed", "source", "selection", "frontier"):
            with self.subTest(case=case):
                report, protocol, episodes = make_fixtures()
                if case == "report":
                    report = None
                elif case == "protocol":
                    protocol = []
                elif case == "methods":
                    report["required_methods"] = ["ndu", "ndu"]
                elif case == "point":
                    report["points"][0] = []
                elif case == "score":
                    episodes[0]["score"] = None
                elif case == "trajectory":
                    episodes[0]["trajectory"] = []
                elif case == "actions":
                    episodes[0]["trajectory"]["actions"] = "eight actions"
                elif case == "seed":
                    episodes[0]["seed"] = []
                elif case == "source":
                    episodes[0]["score"]["source_id"] = []
                elif case == "selection":
                    report["selection"]["chosen_risk_weight"] = float("nan")
                elif case == "frontier":
                    report["empirical_frontier"] = [[]]
                with self.assertRaises(EvidenceError):
                    evaluate_capabilities(report, protocol, episodes)

    def test_cli_parses_the_single_hashed_snapshot_and_protects_its_inputs(self):
        import hashlib
        from unittest import mock
        import capability_gate

        report, protocol, episodes = make_fixtures()
        payloads = {
            "report": json.dumps(report).encode(),
            "protocol": json.dumps(protocol).encode(),
            "episodes": b"".join(json.dumps(row).encode() + b"\n" for row in episodes),
        }
        pins = {name: hashlib.sha256(raw).hexdigest() for name, raw in payloads.items()}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = {"report": root / "results/summary-report.json",
                     "protocol": root / "code/protocol.json",
                     "episodes": root / "raw/test.episodes.jsonl"}
            for name, path in paths.items():
                path.parent.mkdir(parents=True)
                path.write_bytes(payloads[name])
            output = root / "receipts/readiness.json"
            args = ["--bundle-root", str(root), "--output", str(output)]
            # Only synthetic test inputs use substituted pins. Published v1
            # trust roots remain unchanged in production.
            with mock.patch.dict(capability_gate.PINNED_V1_SHA256, pins, clear=True):
                with mock.patch.object(capability_gate, "read_bounded_file",
                                       wraps=capability_gate.read_bounded_file) as reader:
                    self.assertEqual(capability_gate.main(args), 2)
                self.assertEqual(reader.call_count, 3)
                self.assertEqual({call.args[0] for call in reader.call_args_list}, set(paths.values()))
                result = json.loads(output.read_text())
                self.assertTrue(result["pinned_v1_evidence_verified"])
                self.assertEqual(result["measurement_receipt_hashes"], pins)
                self.assertFalse(result["all_scientific_gates_closed"])
                for path in paths.values():
                    self.assertEqual(capability_gate.main(
                        ["--bundle-root", str(root), "--output", str(path)]), 2)
            self.assertEqual({name: path.read_bytes() for name, path in paths.items()}, payloads)


if __name__ == "__main__":
    unittest.main()
