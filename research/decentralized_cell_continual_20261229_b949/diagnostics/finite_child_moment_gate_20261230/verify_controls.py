"""Independent Fraction polygon clipping; never imports the candidate modules."""
import hashlib
import json
from pathlib import Path
import sys
from fractions import Fraction

controls_path, captured_path = sys.argv[1:]
controls = json.loads(Path(controls_path).read_text())
raw = Path(captured_path).read_bytes()
records = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
assert records[0]["record"] == "entered" and records[-1]["record"] == "captured"
assert records[0]["input_sha256"] == hashlib.sha256(Path(controls_path).read_bytes()).hexdigest()
rows = records[1:-1]
assert len(rows) == 38
assert [r["id"] for r in rows] == [s["id"] for s in controls["gate_cases"] + controls["integration_cases"]]
checks = 0


def require(condition, label):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(label)


def polygon_intersection(support, box):
    polygon = [(x, x * x) for x in sorted(set(support))]
    lo, hi, low_second, high_second = box
    if lo > hi or low_second > high_second:
        return []
    for a, b, c in ((1, 0, -lo), (-1, 0, hi), (0, 1, -low_second), (0, -1, high_second)):
        if not polygon:
            return []
        output = []
        previous = polygon[-1]
        pv = a * previous[0] + b * previous[1] + c
        for current in polygon:
            cv = a * current[0] + b * current[1] + c
            if (pv >= 0) != (cv >= 0):
                t = pv / (pv - cv)
                output.append(tuple(previous[i] + t * (current[i] - previous[i]) for i in (0, 1)))
            if cv >= 0:
                output.append(current)
            previous, pv = current, cv
        polygon = output
    return polygon


status_counts = {}
for row in rows:
    status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    attempt = row["attempt"]
    require(attempt["authority"] == "DENY_ALL", row["id"] + " attempt authority")
    require(attempt["attempted_units"] == sum(attempt["categories"].values()), row["id"] + " counted work")
    require(attempt["total_limit"] == 8192, row["id"] + " original total limit")
    if row["status"] == "COMPLETE":
        require(row["result"]["authority"] == "DENY_ALL", row["id"] + " result authority")
        require(row["result"]["natural_population_coverage"] is None, row["id"] + " no coverage")
        require(row["result"]["actual_host_fee"] is None, row["id"] + " no host fee")
    else:
        require(row["result"] is None, row["id"] + " no partial result")
        require(attempt["categories"]["inverse_entries"] == 0, row["id"] + " before outward backup")
        if "failure" in row:
            failure = row["failure"]
            require(all(failure[k] is None for k in ("root", "policy", "gap")), row["id"] + " no partial plan")

for spec, row in zip(controls["gate_cases"], rows[:26]):
    support, box = tuple(map(Fraction, spec["support"])), tuple(map(Fraction, spec["box"]))
    polygon = polygon_intersection(support, box)
    require(bool(polygon) == spec["compatible"], spec["id"] + " frozen mathematical expectation")
    expected_status = "COMPLETE" if polygon else "EMPTY_MOMENT_SET"
    require(row["status"] == expected_status, spec["id"] + " candidate versus independent polygon")
    require(row["attempt"]["categories"]["inverse_entries"] == 0, spec["id"] + " exact-only gate")
    if polygon:
        mean, second = (Fraction(int(x["numerator"]), int(x["denominator"]))
                        for x in row["result"]["witness"])
        require(box[0] <= mean <= box[1] and box[2] <= second <= box[3], spec["id"] + " witness in box")
        require(bool(polygon_intersection(support, (mean, mean, second, second))), spec["id"] + " witness in hull")

for spec, row in zip(controls["integration_cases"], rows[26:]):
    require(row["status"] == spec["status"], spec["id"] + " actual entry status")
    if spec["status"] == "COMPLETE":
        result = row["result"]
        require(len(result["policy"]) == result["node_count"], spec["id"] + " complete policy")
        require(row["attempt"]["categories"]["finite_support_actions"] == result["action_count"],
                spec["id"] + " all action gates")
    if spec["id"] in ("I03", "I12"):
        require("finite child critic hull" in row["attempt"]["original_error"]["message"],
                spec["id"] + " actual finite support rejection")
    if spec["id"] == "I05":
        require("complete critic identity differs" in row["attempt"]["original_error"]["message"],
                "I05 whole critic binding remains")
    if spec["id"] == "I10":
        require(row["attempt"]["deadline_expired"], "I10 late gate closes")
        require(row["followup"]["status"] == "TIMED_OUT" and row["followup"]["result"] is None,
                "I10 shared deadline stays expired")
    if spec["id"] == "I11":
        require(row["attempt"]["categories"]["finite_support_actions"] == 65,
                "I11 rejected work tick retained")

require(records[-1]["calls"] == {"private_gate": 26, "bounded_work_loop": 1, "bind_critic": 11,
        "residual_bounds": 7, "persistent_deadline_backup": 1}, "actual invocation count")
print(json.dumps({"schema": "hepta.finite-child-moment-controls-result.v1",
    "source_commit": records[0]["source_commit"], "candidate_sha256": hashlib.sha256(raw).hexdigest(),
    "exact_gate_cases": 26, "compatible": 15, "incompatible": 11, "integration_cases": 12,
    "status_counts": status_counts, "checks": checks, "calls": records[-1]["calls"],
    "independent_reference": "exact Fraction convex polygon half-plane clipping",
    "all_planned_controls_matched": True, "original_qualification_cases_executed": 0,
    "original_data_training": 0, "model_forwards": 0, "native_runs": 0,
    "natural_population_coverage": None, "authority": "DENY_ALL"}, sort_keys=True))
