"""Independent exact policy DP from original words, not Rust bound formulas."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

ARMS = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH")


def exact_values(graph, actions):
    n = len(actions)
    values = [F(0)] * n
    order = sorted(range(n), key=lambda i: (graph["states"][i]["tick"], i), reverse=True)
    for i in order:
        a = actions[i]
        if a in (0, 4, 5):
            values[i] = F(graph["terminal"][i][a])
        else:
            values[i] = sum((F(p) * (values[j] - F(fee)) for p, j, fee in graph["edges"][i][a-1]), F(0))
    return values


def run(inputs, outputs, destination):
    start = time.process_time()
    protocol = json.loads((Path(__file__).parent / "PROTOCOL.json").read_text())
    all_results, exact_passes, row_checks = {}, 0, 0
    for domain in protocol["cases"]:
        raw = (inputs / f"{domain}.reference.private.json").read_bytes()
        ref = json.loads(raw)
        g, order = ref["graph"], ref["order"]
        root = g["initial"]
        exact = {arm: exact_values(g, ref["arms"][arm]["actions"]) for arm in ARMS}
        exact_passes += 4
        records = [json.loads(line) for line in (outputs / f"{domain}.jsonl").read_text().splitlines()]
        assert len(records) == 16
        case = {"states": len(order), "exact_gains": {}, "bounds": []}
        for arm in ARMS:
            gain = exact[arm][root] - exact["KEEP"][root]
            case["exact_gains"][arm] = {"display": float(gain), "numerator": str(gain.numerator), "denominator": str(gain.denominator)}
        for record, (radius, arm) in zip(records, ((radius, arm) for radius in protocol["relative_transition_radii"] for arm in range(4))):
            assert record["radius"] == radius and record["arm"] == arm
            assert record["root"] == order.index(root)
            assert len(record["rows"]) == len(order)
            strict_tightening = 0
            for new_i, old_i in enumerate(order):
                lo, hi, clo, chi, ce, ke = map(F, record["rows"][new_i])
                d = exact[ARMS[arm]][old_i] - exact["KEEP"][old_i]
                assert lo <= clo <= d <= chi <= hi
                assert abs(exact[ARMS[arm]][old_i] - F(ref["arms"][ARMS[arm]]["values"][old_i])) <= ce
                assert abs(exact["KEEP"][old_i] - F(ref["arms"]["KEEP"]["values"][old_i])) <= ke
                strict_tightening += (clo > lo or chi < hi)
                row_checks += 1
            row = record["rows"][record["root"]]
            decision = "STRICT_IMPROVEMENT" if row[2] > 0 else "NONINFERIOR" if row[2] == 0 else "STRICT_REGRESSION" if row[3] < 0 else "INCONCLUSIVE"
            assert decision == record["decision"]
            case["bounds"].append({"radius": radius, "arm": ARMS[arm], "independent": row[:2],
                "coupled": row[2:4], "decision": decision, "strictly_tightened_rows": strict_tightening,
                "accepted_by_outer_guard": row[2] >= 0})
        all_results[domain] = case
    result = {"status": "COMPLETE", "scope": protocol["scope"], "cases": all_results,
        "exact_policy_value_passes": exact_passes, "independent_exact_row_checks": row_checks,
        "validation_self_cpu_seconds": time.process_time()-start,
        "new_model_forwards": 0, "new_training": 0, "new_weight_edits": 0,
        "original_6592_quality_failure_unchanged": True, "production_adoption": False}
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "exact_passes": exact_passes, "row_checks": row_checks,
        "cpu_seconds": result["validation_self_cpu_seconds"]}))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
