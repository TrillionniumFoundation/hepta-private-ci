#!/usr/bin/env python3
"""Read archived v3 arrays and provenance; standard library, no science rerun."""
import argparse
import ast
import hashlib
import json
import math
import struct
import zipfile
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

COMMIT = "03c0f01d6ebd195be1efaf845d5ac9868e4b8a35"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_array(archive, name, shape, dtype):
    raw = archive.read(name + ".npy")
    if raw[:6] != b"\x93NUMPY": raise ValueError("NPY magic")
    version = tuple(raw[6:8])
    if version == (1, 0): start, length = 10, struct.unpack("<H", raw[8:10])[0]
    elif version == (2, 0): start, length = 12, struct.unpack("<I", raw[8:12])[0]
    else: raise ValueError("Unexpected NPY version")
    header = ast.literal_eval(raw[start:start + length].decode("latin1"))
    if header != {"descr": dtype, "fortran_order": False, "shape": shape}:
        raise ValueError("Unexpected NPY layout")
    code = {"<f8": "d", "|i1": "b"}[dtype]
    return struct.unpack("<" + str(math.prod(shape)) + code, raw[start + length:])

def decimal_outward(q, up=False, places=20):
    q = F(q); scale = 10 ** places; numerator = q.numerator * scale
    n = -((-numerator) // q.denominator) if up else numerator // q.denominator
    prefix = "-" if n < 0 else ""; n = abs(n)
    return prefix + str(n // scale) + "." + str(n % scale).zfill(places)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempt", type=Path); parser.add_argument("frozen", type=Path)
    parser.add_argument("review", type=Path); parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    science = args.attempt / "science"; results = science / "results_v3"
    protocol = json.loads((science / "PROTOCOL.json").read_text())
    receipts = {name: json.loads((args.attempt / name).read_text()) for name in ("CLAIM.json", "DELIVERY.json")}
    for receipt in receipts.values():
        assert receipt["source_commit"] == COMMIT
        assert receipt["protocol_sha256"] == sha(science / "PROTOCOL.json")
        assert receipt["source_sha256"] == sha(science / "run_v3.py")
    source_hashes = {}
    for name, expected in protocol["source_sha256"].items():
        assert sha(science / name) == expected == sha(args.frozen / name)
        source_hashes[name] = expected
    assert (science / "PROTOCOL.json").read_bytes() == (args.frozen / "PROTOCOL.json").read_bytes()
    source_hashes["PROTOCOL.json"] = sha(science / "PROTOCOL.json")
    original = json.loads((results / "RESULT.json").read_text())
    assert sha(results / "GRID.npz") == original["grid_sha256"]
    review = json.loads(args.review.read_text())
    reviewed = {row["key"]: row for row in review["profiles"]}
    controls = {row["key"]: row for row in json.loads((science / "BASELINE_FITS_V2.json").read_text())}
    summaries = []
    with zipfile.ZipFile(results / "GRID.npz") as archive, localcontext() as decimal_context:
        decimal_context.prec = 90
        eta = read_array(archive, "eta", (4097,), "<f8")
        assert eta == tuple(j / 2048 for j in range(4097))
        stored_truth = read_array(archive, "true_ce", (4097, 2), "<f8")
        truth = []
        for j, risk in enumerate(eta):
            if risk == 0:
                risky = Decimal(3) / 4
            else:
                e = Decimal.from_float(risk); t = Decimal(7) * e / 4
                risky = Decimal(3) / 4 - ((t.exp() + (-t).exp()) / 2).ln() / e
            truth.append((Decimal(1) / 2, risky))
            assert float(truth[-1][0]) == stored_truth[2 * j]
            assert float(truth[-1][1]) == stored_truth[2 * j + 1]
        expected_members = {"eta.npy", "true_ce.npy"}
        for profile in original["profiles"]:
            key = profile["key"]; fit_path = results / (key + "_FIT.json")
            fit = json.loads(fit_path.read_text()); evidence = reviewed[key]
            assert evidence["status"] == "reviewed" and sha(fit_path) == evidence["input_sha256"]
            coefficients = fit["full_coefficients"]
            control_match = None
            if fit["arm"] == "mean":
                control = controls[key.replace("mean_", "anchored_")]
                control_match = [float(x).hex() for x in coefficients] == [float(x).hex() for x in control["full_coefficients"]]
                assert control_match
            scores = read_array(archive, key + "_scores", (4097, 2), "<f8")
            choices = read_array(archive, key + "_choices_budget2", (4097,), "|i1")
            regrets = read_array(archive, key + "_regrets_budget2", (4097,), "<f8")
            errors = read_array(archive, key + "_absolute_errors", (4097, 2), "<f8")
            expected_members.update(key + suffix + ".npy" for suffix in ("_scores", "_choices_budget2", "_regrets_budget2", "_absolute_errors"))
            for j, risk in enumerate(eta):
                x = risk / 2.0; powers = [1.0, x, x * x, (x * x) * x]
                for action in (0, 1):
                    score = math.fsum(coefficients[4 * action + k] * powers[k] for k in range(4))
                    assert score == scores[2 * j + action]
                    assert float(abs(Decimal.from_float(score) - truth[j][action])) == errors[2 * j + action]
                assert choices[j] == int(scores[2 * j + 1] > scores[2 * j])
                assert math.isfinite(regrets[j]) and regrets[j] >= 0
                assert float(max(truth[j]) - truth[j][choices[j]]) == regrets[j]
            grids = {}
            for label, indices in (("original_grid", range(0, 4097, 128)), ("fixed_dense_grid", range(4097))):
                maximum = max(regrets[j] for j in indices); wrong = sum(regrets[j] > 0 for j in indices)
                published = profile["policy"][label]
                assert maximum == published["maximum_actual_regret_budget2"]
                assert wrong == published["wrong_choice_count_budget2"]
                grids[label] = {"point_count": len(indices), "maximum_regret": maximum,
                               "maximizing_eta_hex": [eta[j].hex() for j in indices if regrets[j] == maximum],
                               "maximizing_eta": [eta[j] for j in indices if regrets[j] == maximum],
                               "wrong_choice_count": wrong}
            intervals = {}
            for label in ("exact_policy_sup_regret_bounds_budget_2", "conditional_float_sup_regret_bounds_budget_2"):
                lo, hi = evidence[label]
                intervals[label] = [decimal_outward(lo), decimal_outward(hi, True)]
            roots = [[decimal_outward(a), decimal_outward(b, True), count]
                     for a, b, count in evidence["roots_eta_with_distinct_counts"]]
            best = max(evidence["represented_eta_lower_bound_witnesses"], key=lambda row: F(row["regret_lower"]))
            sample = float.fromhex(best["eta_hex"]); x = sample / 2.0
            powers = [1.0, x, x * x, (x * x) * x]
            witness_scores = [math.fsum(coefficients[4 * action + k] * powers[k] for k in range(4)) for action in (0, 1)]
            assert ("risky" if witness_scores[1] > witness_scores[0] else "safe") == best["action"]
            summaries.append({"key": key, "fit_sha256": sha(fit_path), "grid_readback": grids,
                              "all_4097_scores_and_choices_reproduced_from_archived_coefficients": True,
                              "all_4097_regrets_and_8194_errors_match_Decimal90_readback": True,
                              "mean_control_coefficients_float_hex_equal_to_v2": control_match,
                              "roots_eta_outward_decimal": roots, "sup_regret_outward_decimal": intervals,
                              "best_represented_input_witness": best,
                              "best_witness_actual_binary64_scores": witness_scores,
                              "best_witness_regret_lower_outward_decimal": decimal_outward(best["regret_lower"]),
                              "gradient_norm_recorded_by_original_fit": fit["production_gradient_norm"],
                              "solver_updates_recorded_by_original_fit": fit["solver"]["updates"]})
        assert set(archive.namelist()) == expected_members
    report = {"schema": "hepta.ce-moment-grid-readback.v1", "declared_source_commit": COMMIT,
              "source_binding": "Both original runtime receipts name this commit; collected bytes equal frozen local staging and all protocol hashes. This reader does not perform a fresh Git tree lookup.",
              "source_hashes": source_hashes, "receipt_hashes": {name: sha(args.attempt / name) for name in receipts},
              "result_sha256": sha(results / "RESULT.json"), "grid_sha256": sha(results / "GRID.npz"),
              "review_sha256": sha(args.review), "reviewer_source_sha256": review["source_sha256"],
              "readback_source_sha256": sha(Path(__file__)), "profiles": summaries,
              "all_checks_passed": True, "training_or_sampling_performed": False,
              "all_archive_members_read": True, "common_grid_scalar_count": 4097 * 3,
              "profile_grid_scalar_count": 4097 * 6 * 4, "total_grid_scalar_count": 4097 * 27,
              "truth_readback": "Decimal 90-digit fixed-law evaluation at saved eta inputs; numerical consistency check, separate from Fraction interval proof",
              "reviewer_adaptation": "None; exact same 186-line Fraction reviewer and source hash as v2",
              "original_zero_regret_gate": original["zero_regret_gate"]}
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2); output.write("\n")
    print(json.dumps({"all_checks_passed": True, "profiles": len(summaries), "output": str(args.output)}))

if __name__ == "__main__": main()
