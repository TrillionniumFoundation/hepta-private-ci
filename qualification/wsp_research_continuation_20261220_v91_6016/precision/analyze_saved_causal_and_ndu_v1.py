"""Exact arithmetic on completed artifacts; no model, candidate, or selection."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import gzip
import hashlib
import json
import sys
import time

sys.set_int_max_str_digits(0)
START, CPU = time.monotonic(), time.process_time()
ROOT = Path(__file__).resolve().parent
Q = "target012_q147_RN32_read_f64"
NETWORK = "target012_network4324_RN32_read_f64"
ORIGINAL = "target012_original_f64"
INPUTS = {}


def read(relative):
    raw = (ROOT / relative).read_bytes()
    INPUTS[relative] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return json.loads(gzip.decompress(raw) if relative.endswith(".gz") else raw)


def pair(value):
    return {"exact": str(value), "display": float(value)}


rows = read("causal_actual/outputs/ALL45_ACTUAL_MARGIN_AND_WEIGHT_CONTRIBUTIONS.json.gz")
worlds = read("causal_actual/outputs/ALL35_EXACT_CAUSAL_SUMMARIES.json.gz")
stats = read("actual/outputs/ALL_COMPARISONS.json.gz")
assert len(rows) == 45 and len(worlds) == 35
summary = {"schema": "saved-target012-causal-and-NDU-analysis-v1", "posthoc": True,
           "new_model_calls": 0, "new_candidates": 0, "new_worlds": 0}
transitions, checked_terms = Counter(), 0
all_terms, score_lookup = {}, {}
for row in rows:
    gap0, gap1 = F(row["old_score_gap_exact"]), F(row["new_score_gap_exact"])
    exact = sum((F(term["signed_gap_contribution_exact"])
                 for term in row["all_storage_contributions"]), F(0))
    residual = F(row["F64_arithmetic_gap_shift_residual"])
    assert exact == F(row["exact_storage_gap_shift"])
    assert gap1 - gap0 == exact + residual == F(row["actual_gap_shift"])
    assert gap0 >= 0 and gap1 <= 0
    checked_terms += len(row["all_storage_contributions"])
    transitions[str(row["old_action"]) + "->" + str(row["new_action"])] += 1
    key = (row["world"], row["state_index"])
    score_lookup[key] = row
    all_terms[key] = sorted(row["all_storage_contributions"],
                            key=lambda term: abs(F(term["signed_gap_contribution_exact"])),
                            reverse=True)
assert checked_terms == 3528
summary["margin"] = {
    "equations_exact": len(rows), "coordinate_terms_exact": checked_terms,
    "transitions": dict(transitions),
    "old_positive": sum(F(row["old_score_gap_exact"]) > 0 for row in rows),
    "new_negative": sum(F(row["new_score_gap_exact"]) < 0 for row in rows),
    "old_gap_min": pair(min(F(row["old_score_gap_exact"]) for row in rows)),
    "old_gap_max": pair(max(F(row["old_score_gap_exact"]) for row in rows)),
    "new_gap_min": pair(min(F(row["new_score_gap_exact"]) for row in rows)),
    "new_gap_max": pair(max(F(row["new_score_gap_exact"]) for row in rows)),
    "max_abs_F64_residual": pair(max(abs(F(row["F64_arithmetic_gap_shift_residual"])) for row in rows)),
    "min_abs_storage_shift": pair(min(abs(F(row["exact_storage_gap_shift"])) for row in rows)),
    "max_abs_storage_shift": pair(max(abs(F(row["exact_storage_gap_shift"])) for row in rows)),
}
causes = {}
for law in ("learned", "independent"):
    changes = []
    negative_worlds = []
    changed_at_positive_occupancy = set()
    first_divergence_positive = set()
    for world in worlds:
        record = world["laws"][law]
        a = record["decompositions"][Q]
        b = record["decompositions"][NETWORK]
        assert F(a["root_difference"]) == F(b["root_difference"])
        assert F(record["root_network_minus_q147"]) == 0
        assert record["all_rounded_endpoint_differences_unreachable_under_both"]
        for endpoint in (a, b):
            assert sum((F(x["occupancy_advantage_contribution"]) for x in endpoint["changes"]), F(0)) == F(endpoint["root_difference"])
            assert sum((F(x["first_divergence_contribution"]) for x in endpoint["changes"]), F(0)) == F(endpoint["root_difference"])
        if F(a["root_difference"]) < 0:
            negative_worlds.append({"world": world["world"], "root_difference": pair(F(a["root_difference"]))})
        for change in a["changes"]:
            key = (world["world"], change["state"])
            assert key in score_lookup
            if F(change["new_policy_occupancy"]) > 0:
                changed_at_positive_occupancy.add(key)
            if F(change["first_divergence_probability"]) > 0:
                first_divergence_positive.add(key)
                original = score_lookup[key]
                changes.append({"world": key[0], "state": key[1],
                    "old_action": change["old_action"], "new_action": change["new_action"],
                    "first_divergence_probability": pair(F(change["first_divergence_probability"])),
                    "conditional_value_change": pair(F(change["conditional_new_minus_old_value"])),
                    "first_divergence_contribution": pair(F(change["first_divergence_contribution"])),
                    "old_score_gap": pair(F(original["old_score_gap_exact"])),
                    "new_score_gap": pair(F(original["new_score_gap_exact"])),
                    "largest_five_storage_terms": [{"action": t["action"], "coefficient": t["coefficient"],
                        "field": t["field"], "contribution": pair(F(t["signed_gap_contribution_exact"]))}
                        for t in all_terms[key][:5]]})
    changes.sort(key=lambda x: F(x["first_divergence_contribution"]["exact"]))
    causes[law] = {"negative_roots": negative_worlds, "positive_occupancy_changed_states": len(changed_at_positive_occupancy),
                   "positive_first_divergence_states": len(first_divergence_positive), "first_divergences": changes}
summary["causal"] = causes

# U = mean_return - kappa * pooled_loss_CVaR95 - c * expected_calls.
# c is an additional call penalty; costs already included in return are not removed.
ndu = {}
for law in ("learned", "independent"):
    comparisons = {}
    for parent in ("e6", ORIGINAL):
        comparison = stats[law][Q]["comparisons"][parent]
        mean = F(comparison["mean_delta"]["exact"])
        risk = F(comparison["pooled_CVaR95_loss_delta"]["exact"])
        calls = F(comparison["calls_delta"]["exact"])
        assert mean < 0 and risk > 0 and calls < 0
        intercept, slope = -mean / -calls, risk / -calls
        comparisons[parent] = {"delta_mean": pair(mean), "delta_pooled_loss_CVaR95": pair(risk),
            "delta_calls": pair(calls), "break_even_additional_call_cost_intercept": pair(intercept),
            "break_even_additional_call_cost_risk_slope": pair(slope),
            "rounding_worse_at_c_zero_for_all_nonnegative_kappa": True}
    ndu[law] = comparisons
summary["NDU"] = ndu
summary["input_identities"] = INPUTS
summary["CPU_seconds"] = time.process_time() - CPU
summary["wall_seconds"] = time.monotonic() - START
out = ROOT / "SAVED_CAUSAL_AND_NDU_ANALYSIS.json"
out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps({"completed": True, "rows": len(rows), "terms": checked_terms,
    "CPU_seconds": summary["CPU_seconds"], "wall_seconds": summary["wall_seconds"],
    "margin_display": {k: v.get("display") if isinstance(v, dict) and "display" in v else v
                       for k, v in summary["margin"].items()},
    "causal_counts": {k: {s: len(v[s]) if isinstance(v[s], list) else v[s]
                         for s in ("negative_roots", "positive_occupancy_changed_states", "positive_first_divergence_states")}
                      for k, v in causes.items()},
    "NDU_break_even_display": {law: {parent: {key: value["display"] for key, value in comp.items()
                         if key.startswith("break_even")}
                         for parent, comp in values.items()} for law, values in ndu.items()}}, sort_keys=True))
