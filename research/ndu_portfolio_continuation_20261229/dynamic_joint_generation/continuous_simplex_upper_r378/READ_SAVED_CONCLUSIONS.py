"""Inspect preserved coefficients and interval conclusions; no evaluator imports."""
from pathlib import Path
from fractions import Fraction as Q
import hashlib
import itertools
import json
import math
import os

ROOT = Path("/workspace/scratch/282018167c22/ndu_r378_simplex_upper_execution_v2")
RETAIN = Path("/workspace/scratch/282018167c22/ndu_r378_simplex_upper_retention_v2")
manifest = json.loads((RETAIN / "RETENTION_MANIFEST.json").read_bytes())
pins = {row["path"]: row for row in manifest["members"]}
checks = 0

def check(ok, label):
    global checks
    checks += 1
    if not ok:
        raise ValueError(label)

def read(name):
    raw = (ROOT / name).read_bytes()
    pin = pins["actual/" + name]
    check(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "actual byte pin")
    return json.loads(raw)

result, audit, owner = read("science/RESULT.json"), read("science/AUDIT.json"), read("OWNER_RESULT.json")
check(owner["child_exit_code"] == 0 and owner["complete"] and owner["error"] is None and not owner["timeout"], "owner terminal")
check(result["status"] == "COMPLETE_GLOBAL_VERTEX_PROOF" and result["exit_code"] == 0, "science terminal")
check(result["primary_failure"] is None and result["cleanup_failures"] == [], "science failure fields")
check(result["source_before"] == result["source_after"], "frozen sources unchanged")
check(audit["status"] == "ALL_COMPUTED_RECORDS_EQUAL", "independent original check")
expected = list(itertools.product((0, 1), repeat=4))[:-1]
check([tuple(x["progress"]) for x in result["state_bounds"]] == expected, "15 conclusion states")
check([tuple(x["progress"]) for x in audit["rows"]] == expected, "15 independently checked states")
rows, minimum = [], {"first": [], "second": []}
counts = {"mean": 0, "first": 0, "second": 0, "first_directions": 0, "second_directions": 0}
for progress, bound, independent in zip(expected, result["state_bounds"], audit["rows"]):
    state = read("science/STATE_" + "".join(map(str, progress)) + ".json")
    check(tuple(state["progress"]) == progress, "state identity")
    check(all(state[k] is True for k in ("completed_transfer_proved", "unfinished_exchange_convex_proved", "vertices_global_proved")), "state theorem predicates")
    check(independent["full_record_equal"] is True and independent["vertices_global_proved"] is True, "independent equality")
    unfinished = [i for i, bit in enumerate(progress) if not bit]
    completed = [i for i, bit in enumerate(progress) if bit]
    expected_first = {(i, j) for i in unfinished for j in completed}
    expected_second = set(itertools.combinations(unfinished, 2))
    for kind, directions, degree in (("first", expected_first, 7), ("second", expected_second, 6)):
        check({tuple(d["direction"]) for d in state[kind]} == directions, "complete exchange directions")
        counts[kind + "_directions"] += len(directions)
        observed = 0
        for direction in state[kind]:
            check(direction["degree"] == degree, "coefficient degree")
            check(direction["domain"] == ("full_simplex" if kind == "first" else "unfinished_face"), "direction domain")
            check([f["family"] for f in direction["families"]] == ["eight", "sixty_four"], "both common-psi endpoints")
            for family in direction["families"]:
                coefficients = family["coefficients"]
                size = math.comb(degree + (4 if kind == "first" else len(unfinished)) - 1, degree)
                check(len(coefficients) == size and len({tuple(c["alpha"]) for c in coefficients}) == size, "complete coefficient menu")
                lowers = []
                for c in coefficients:
                    alpha, lo, hi = c["alpha"], Q(c["lower"]), Q(c["upper"])
                    check(len(alpha) == 4 and sum(alpha) == degree and all(type(i) is int and i >= 0 for i in alpha), "Bernstein multi-index")
                    check(kind == "first" or all(alpha[i] == 0 for i in completed), "correct unfinished face")
                    check(lo <= hi and lo >= 0, "nonnegative saved coefficient lower bound")
                    lowers.append(lo)
                lower = min(lowers)
                check(lower == Q(family["minimum_lower"]) and family["proven_nonnegative"] is True, "saved minimum")
                minimum[kind].append((lower, progress, direction["direction"], family["family"]))
                observed += len(coefficients)
        check(observed == independent[kind + "_coefficients_compared"], "independent per-state count")
        counts[kind] += observed
    means = state["mean_coefficients"]
    check(len(means) == 165 and len({tuple(c["alpha"]) for c in means}) == 165, "complete degree-eight mean coefficients")
    for c in means:
        check(sum(c["alpha"]) == 8 and len(c["alpha"]) == 4 and all(type(i) is int and i >= 0 for i in c["alpha"]), "mean multi-index")
        check(Q(c["lower"]) <= Q(c["upper"]), "mean interval")
    check(max(Q(c["upper"]) for c in means) == Q(state["mean_upper"]), "mean upper")
    counts["mean"] += len(means)
    upper = Q(bound["saved_grid_interval"][1])
    policy_lower = Q(bound["saved_policy_interval"][0])
    check(Q(bound["new_continuous_upper"]) == upper and Q(bound["new_policy_gap_upper"]) == upper - policy_lower, "saved interval gap")
    check(bound["vertices_global_proved"] is True, "whole-simplex conclusion")
    rows.append({"progress": list(progress), "upper": str(upper), "policy_lower": str(policy_lower), "gap": str(upper-policy_lower)})
check(counts == {"mean": 2475, "first": 11520, "second": 1764, "first_directions": 48, "second_directions": 24}, "total menus")
check(sum(counts[k] for k in ("mean", "first", "second")) == 15759, "total coefficient count")
check(Q(rows[0]["gap"]) == Q(3, 2**32), "initial gap")
minimum_rows = {}
for kind, values in minimum.items():
    x = min(values, key=lambda row: row[0])
    minimum_rows[kind] = {"lower": str(x[0]), "progress": list(x[1]), "direction": x[2], "family": x[3], "decimal_display": float(x[0])}
summary = {"schema": "hepta.r378.replication.saved-conclusions-review.v1", "passed": True,
           "scope": "saved coefficient signs, finite domain indexing, and interval subtraction only; no polynomial regeneration",
           "checks": checks, "coefficient_intervals_read": 15759, "counts": counts,
           "global_minimum_lower": minimum_rows, "all_direction_coefficients_strictly_positive": all(x[0] > 0 for values in minimum.values() for x in values), "initial": rows[0], "all_state_gaps": rows,
           "new_candidate_calls": 0, "new_independent_checker_calls": 0,
           "new_risk_calls": 0, "new_H_inverse_calls": 0, "new_isqrt_calls": 0, "new_model_calls": 0}
raw = (json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
path = RETAIN / "SAVED_CONCLUSIONS_REVIEW.json"
with path.open("xb") as f:
    assert f.write(raw) == len(raw)
    f.flush()
    os.fsync(f.fileno())
assert path.read_bytes() == raw
print(json.dumps({"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "summary": summary}, ensure_ascii=False))
