"""Behavioral guards for saved evidence and causal-tree reconstruction; no new samples."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

import saved_risk_bridge as B

ROOT = Path(__file__).resolve().parent
RISK = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT.parent / "risk_boundary_r0"
PROVENANCE = json.loads((ROOT / "INPUT_PROVENANCE_R0.json").read_bytes())
DATA = {name: json.loads(B.verified_bytes(RISK/pin["relative_path"], pin)) for name, pin in PROVENANCE.items()}
RECORDS = DATA["SAVED_RISK_REVIEW_R3.json"]["fresh_records"]
FROZEN = {(r["family"], r["replica"]): r for r in DATA["FROZEN_CANDIDATES_R0.json"]["records"]}
PANEL = DATA["RISK_PROTOCOL_R0.json"]["fresh_panel"]
spec = importlib.util.spec_from_file_location("bridge_test_fee", ROOT/"../fee_aware_action_r0/fee_aware_action.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


class SavedBridgeTests(unittest.TestCase):
    def test_accepted_domain_and_rejected_full_domain(self):
        for accepted in (True, False):
            row = next(r for r in RECORDS if r["accepted"] is accepted)
            actual = B.risk_domain(row, FROZEN[row["family"], row["replica"]], PANEL)
            expected_domain = row["fees"][0]["risk_domain_words"] if accepted else B.FULL_DOMAIN
            self.assertEqual(actual, {"a": row["alternate_word"], "c": row["shrink_word"],
                "d": row["risk_boundary_word"], "saved_gate_accepted": accepted,
                "proposed_domain_words": row["fees"][0]["risk_domain_words"],
                "effective_domain_words": expected_domain,
                "source": "saved_single_side_event" if accepted else "unshrunk_declared_domain"})

    def test_known_simulation_truth_is_not_admission(self):
        row = copy.deepcopy(RECORDS[0]); original = copy.deepcopy(row)
        frozen = FROZEN[row["family"], row["replica"]]
        expected = B.risk_domain(row, frozen, PANEL)
        row["risk_domain_contains_known_law"] = not row["risk_domain_contains_known_law"]
        self.assertEqual(B.risk_domain(row, frozen, PANEL), expected)
        self.assertEqual(RECORDS[0], original)

    def test_changed_candidate_and_boundary_refused(self):
        for field in ("alternate_word", "shrink_word", "risk_boundary_word"):
            row = copy.deepcopy(RECORDS[0]); row[field] += 1
            with self.assertRaises(ValueError):
                B.risk_domain(row, FROZEN[row["family"], row["replica"]], PANEL)

    def test_earlier_crossing_or_missing_prefix_refused(self):
        for change in ("earlier", "missing"):
            row = copy.deepcopy(RECORDS[0])
            if change == "earlier": row["prefixes"][0]["accepted"] = True
            else: row["prefixes"].pop(0)
            with self.assertRaises(ValueError):
                B.risk_domain(row, FROZEN[row["family"], row["replica"]], PANEL)

    def test_budget_relabel_or_boolean_round_refused(self):
        for key, value in (("series_round", 1), ("series_round", False), ("threshold", 1920)):
            panel = copy.deepcopy(PANEL); panel[key] = value
            with self.assertRaises(ValueError):
                B.risk_domain(RECORDS[0], FROZEN["quarter", 0], panel)

    def test_complete_tree_and_positive_multiplier_required(self):
        actions = {(d, p): 0 for d in range(5) for p in range(1 << d)}
        self.assertEqual(B.path_wealth(actions, B.F(1, 200), C), [B.F(1)] * 32)
        for change in ("missing", "boolean", "insolvent"):
            invalid = dict(actions)
            if change == "missing": del invalid[0, 0]
            else: invalid[0, 0] = True if change == "boolean" else B.K-1
            with self.assertRaises(ValueError): B.path_wealth(invalid, B.F(1), C)

    def test_endpoint_minimum_uses_both_closed_endpoints(self):
        catalog = DATA["FROZEN_CANDIDATES_R0.json"]["catalog"]
        intervals = [(128, 128)] + [(0, 0)] * 31
        actual = B.endpoint_bounds(intervals, B.FULL_DOMAIN, catalog, C.G.L)
        exact = [B.F(128*((B.Q-t)*catalog[0][0]+t*catalog[0][1]), B.Q*B.D) for t in B.FULL_DOMAIN]
        endpoints = [{"word": t, "lower_q128": str(v.numerator//v.denominator),
                      "upper_q128": str(-((-v.numerator)//v.denominator))} for t, v in zip(B.FULL_DOMAIN, exact)]
        self.assertEqual(actual, {"endpoints": endpoints,
            "minimum_lower_q128": str(min(int(x["lower_q128"]) for x in endpoints)),
            "minimum_upper_q128": str(min(int(x["upper_q128"]) for x in endpoints))})

    def test_changed_bytes_and_existing_output_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"receipt"; path.write_bytes(b"keep")
            pin = {"bytes": 4, "sha256": hashlib.sha256(b"keep").hexdigest()}
            self.assertEqual(B.verified_bytes(path, pin), b"keep")
            path.write_bytes(b"kept")
            with self.assertRaises(ValueError): B.verified_bytes(path, pin)
            with self.assertRaises(FileExistsError): B.main(path)
            self.assertEqual(path.read_bytes(), b"kept")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
