"""Receive saved round-level originals without importing the training candidate or RNG."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACTUAL = ROOT / "actual_run_01"
def sha(b):
    return hashlib.sha256(b).hexdigest()
def frac(x):
    assert isinstance(x, list) and len(x) == 2
    return F(*map(int, x))
def rep(x):
    return [str(x.numerator), str(x.denominator)]
def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")
def need(c, m):
    if not c:
        raise ValueError(m)

result = {"schema": "partition-gradient-read-only-reception-v1", "passed": False,
          "candidate_reexecuted": False, "rng_replayed": False, "rows": []}
try:
    receipt = json.loads((ACTUAL / "ACTUAL_INVOCATION.json").read_bytes())
    for n, expected in receipt["outputs"].items():
        raw = (ACTUAL / n).read_bytes()
        need({"bytes": len(raw), "sha256": sha(raw)} == expected, "output digest " + n)
    for n, expected in receipt["source_after"].items():
        raw = (ROOT / n).read_bytes()
        need({"bytes": len(raw), "sha256": sha(raw)} == expected, "source digest " + n)
    need(receipt["source_before"] == receipt["source_after"], "source changed")
    limits = json.loads((ACTUAL / "CHILD_ACTUAL_LIMITS.json").read_bytes())
    need(limits["pid"] == limits["process_group"] == limits["session"] == receipt["child_pid"],
         "owned process group")
    need(limits["cpu_affinity"] == receipt["limits"]["cpu_affinity"], "affinity")
    need(limits["actual_rlimits"] == {"0": [8, 9], "1": [262144, 262144], "4": [0, 0],
                                     "7": [64, 64], "9": [134217728, 134217728]}, "actual limits")
    tool = json.loads((ROOT / "EXEC_TOOL_ORIGINAL.json").read_bytes())
    completion = tool["completion"]
    observed = json.loads(completion["output"])
    need(completion["exit_code"] == 0 and observed["actual_invocation_complete"], "parent exit")
    need(observed["postpublication_parent_seconds"] <= 12 and observed["group_absent"],
         "whole time and termination")
    need(observed["receipt"]["sha256"] == sha((ACTUAL / "ACTUAL_INVOCATION.json").read_bytes()),
         "parent receipt digest")
    total = sum(p.stat().st_size for p in ACTUAL.rglob("*") if p.is_file())
    need(total == observed["actual_output_bytes_including_receipt"] and total <= 262144, "output total")
    summary = json.loads((ACTUAL / "run_01/summary.json").read_bytes())
    lines = (ACTUAL / "run_01/rounds.jsonl").read_bytes().splitlines(keepends=True)
    need(len(lines) == len(summary["completed_rounds"]) == 4 and summary["complete"], "four complete rounds")
    p = F(1, 4)
    for i, raw in enumerate(lines):
        row = json.loads(raw)
        recorded = summary["completed_rounds"][i]
        need(recorded["row_sha256"] == sha(raw) and recorded["row_bytes"] == len(raw), "round raw digest")
        need(row["round"] == i and row["seed"] == 17001 + i, "fixed round order")
        need(row["completed_paths"] == 65536 and row["randrange_calls_returned"] == 131072, "work counts")
        for key in ("proposal", "audit_after_selection"):
            need(row[key] == recorded[key], "summary versus original row")
        for key in ("rng_before", "rng_after"):
            state = row[key]["state"]
            need(sha(encoded(state)) == row[key]["state_sha256"], "RNG state digest")
            need(state[0] == 3 and len(state[1]) == 625 and state[2] is None, "RNG shape")
            need(row[key]["internal_base_word_count"] is None, "unknown internal count")
        q, a = row["proposal"], row["audit_after_selection"]
        need(frac(q["p"]) == p, "committed policy chain")
        c = q["counts_00_01_10_11"]
        need(len(c) == 4 and all(type(v) is int and v >= 0 for v in c) and sum(c) == 65536, "counts")
        n, d = p.numerator, p.denominator
        g = F(d * (-8*n*c[0] + 8*(d-n)*c[3] + (d-2*n)*(c[1]+c[2])), 4*65536*n*(d-n))
        pc = min(F(3, 4), max(F(1, 4), p - g/3))
        step = pc - p
        margin = -g*step-F(1, 8)*abs(step)-F(3, 2)*step**2
        accepted = margin > 0
        new = pc if accepted else p
        for key, value in (("gradient_estimate", g), ("candidate", pc), ("displacement", step),
                           ("descent_margin", margin), ("committed", new)):
            need(frac(q[key]) == value, "gate exact fraction " + key)
        need(q["update_accepted"] is accepted, "strict margin decision")
        z0, z1 = 1-F(3, 2)*p*(1-p), 1-F(3, 2)*new*(1-new)
        error = abs(g-(3*p-F(3, 2)))
        need(frac(a["partition_before"]) == z0 and frac(a["partition_after"]) == z1, "exact partition")
        need(frac(a["actual_partition_decrease"]) == z0-z1 and frac(a["gradient_error"]) == error,
             "actual decrease and error")
        need(a["gradient_error_event"] is (error <= F(1, 8)), "error event")
        need(not a["used_for_selection"] and (not accepted or z0-z1 >= margin), "descent implication")
        result["rows"].append({"round": i, "accepted": accepted, "p": rep(p), "committed": rep(new),
                               "partition_before": rep(z0), "partition_after": rep(z1), "margin": rep(margin)})
        p = new
    need(frac(summary["committed_policy"]) == p, "final p")
    neg = summary["negative_case"]
    need(neg["proposal"]["counts_00_01_10_11"] == [15872, 16384, 16384, 16896], "negative frozen table")
    need(frac(neg["proposal"]["gradient_estimate"]) == F(1, 16), "negative gradient")
    need(frac(neg["proposal"]["descent_margin"]) == -F(1, 512), "negative gate")
    need(frac(neg["naive_partition_increase"]) == F(1, 1536)
         and not neg["proposal"]["update_accepted"], "negative counterexample")
    need(summary["candidate_accepted"] is False and summary["production_authority"] is False
         and summary["prng_establishes_conditional_iid"] is False, "scope")
    result.update({"passed": True, "actual_output_bytes": total,
                   "accepted_steps": sum(x["accepted"] for x in result["rows"]),
                   "preserved_rounds": 4, "preserved_path_counts": 262144,
                   "ordered_individual_paths_saved": False,
                   "final_class_gap": rep(1-F(3, 2)*p*(1-p)-F(5, 8)),
                   "conditional_iid_established": False})
except Exception as exc:
    result["failure"] = {"type": type(exc).__name__, "message": str(exc)}
with (ROOT / "RECEPTION_REVIEW.json").open("x") as stream:
    json.dump(result, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps(result, sort_keys=True))
if not result["passed"]:
    raise SystemExit(1)
