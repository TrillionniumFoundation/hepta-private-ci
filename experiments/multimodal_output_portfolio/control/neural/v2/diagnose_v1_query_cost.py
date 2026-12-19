#!/usr/bin/env python3
"""Hold v1 gate traces fixed and decompose their observed query charges."""
import argparse
import hashlib
import json
import math
from pathlib import Path

EXPECTED = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
KAPPA, INITIAL, ACTIONS, QUERY = .01 / 18336, 10368, (3504, 3504, 3600, 5328), 2080


def main(args):
    path = Path(args.result)
    if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("frozen v1 result mismatch")
    original = json.loads(path.read_text())
    rows = []
    for run in original["runs"]:
        if set(run["evaluation"]) != {"gate"}:
            raise ValueError("v1 test seal changed")
        causal, fixed = [run["evaluation"]["gate"][key] for key in ("causal", "fixed")]
        n = len(causal["trace"])
        queries = [QUERY * (1 + int(trace[0] >= 0)) for trace in causal["trace"]]
        for i, trace in enumerate(causal["trace"]):
            assert causal["per_example_macs"][i] == INITIAL + queries[i] + sum(ACTIONS[a] for a in trace if a >= 0)
        paid = [u - KAPPA * cost - v + KAPPA * baseline_cost for u, cost, v, baseline_cost in
                zip(causal["per_example_utility"], causal["per_example_macs"], fixed["per_example_utility"], fixed["per_example_macs"])]
        rebate = [KAPPA * fee for fee in queries]
        free = [a + b for a, b in zip(paid, rebate)]
        stored_gap = math.fsum(a - b for a, b in zip(causal["per_example_net"], fixed["per_example_net"])) / n
        paid_gap, price, free_gap = [math.fsum(x) / n for x in (paid, rebate, free)]
        rows.append({**{k: run[k] for k in ("seed", "mode", "arm")}, "n": n,
                     "immediate_stop": sum(t[0] < 0 for t in causal["trace"]),
                     "mean_query_mac": math.fsum(queries) / n, "net_gap_vs_fixed": paid_gap,
                     "query_price": price, "selected_trace_gap_with_free_queries": free_gap,
                     "stored_float32_net_gap": stored_gap, "float32_net_aggregation_difference": stored_gap - paid_gap,
                     "decomposition_roundoff": paid_gap + price - free_gap})
    output = {"schema": "residual-v1-fixed-trace-query-decomposition-v2", "complete": True,
              "source_result_sha256": EXPECTED, "analyzer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "kappa": KAPPA, "rows": rows,
              "paid_positive_runs": sum(r["net_gap_vs_fixed"] > 0 for r in rows),
              "free_query_positive_runs": sum(r["selected_trace_gap_with_free_queries"] > 0 for r in rows),
              "negative_to_positive_runs": sum(r["net_gap_vs_fixed"] <= 0 < r["selected_trace_gap_with_free_queries"] for r in rows),
              "scope": "Float64 recomputation from actual frozen v1 utility/MAC/trace. Rebate holds actions fixed; it is not an executable free-query policy, learned cheaper controller or oracle envelope."}
    Path(args.output).write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: output[k] for k in ("complete", "paid_positive_runs", "free_query_positive_runs", "negative_to_positive_runs")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
