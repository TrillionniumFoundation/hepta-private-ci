"""Arithmetic qualification only; no model capability or confirmation result."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import belief_intervals as I
from r2_contract_v2 import inverse_endpoint, safety, sigmoid, qualify_probability_endpoints


def main():
    cpu, wall = time.process_time(), time.perf_counter()
    points = [0.1, 0.4, math.nextafter(0.5, 0), 0.5, math.nextafter(0.5, 1),
              0.9, math.nextafter(1., 0)]
    rows = []
    for p in points:
        lower, lr = inverse_endpoint(p, "lower")
        upper, ur = inverse_endpoint(p, "upper")
        attainable = lower <= upper
        if attainable:
            assert sigmoid(lower) == p and sigmoid(upper) == p
        else:
            assert sigmoid(lower) > p and sigmoid(upper) < p
        if p == 0.5:
            assert attainable
        assert sigmoid(lower) >= p and sigmoid(math.nextafter(lower, -math.inf)) < p
        assert sigmoid(upper) <= p and sigmoid(math.nextafter(upper, math.inf)) > p
        rows.append({"probability": p, "singleton_attainable": attainable, "lower": lr, "upper": ur})
    assert inverse_endpoint(0., "lower")[0] is None
    assert inverse_endpoint(1., "upper")[0] is None
    negative = safety(.55, .4, [0., -1., -1., -1.], [True]*6, .48, .48)
    assert negative["brier"] and negative["stopping"] and not negative["sign"] and not negative["passed"]
    identity = safety(.4, .4, [0., -1., -1., -1.], [True]*6, 0., 1.)
    assert identity["passed"]
    example = {"parent": .01, "planning_parent_probability": .01, "fixed_q": [0., .98, -1., -1.],
               "mask": [True]*6, "q_lower": 0., "q_upper": 1.}
    brier = I.robust_brier_interval(.01, 0., 1.)
    assert I.action_interval(example["fixed_q"], example["mask"], 1).intersect(brier).empty
    recovered = qualify_probability_endpoints(brier, 1, example)
    assert recovered is not None and recovered[0] == recovered[1] == .01
    source = Path(__file__).with_name("r2_contract_v2.py").read_bytes()
    result = {"status": "passed", "endpoint_pairs": len(rows), "saturated_endpoints": 2,
        "unattainable_singleton_probabilities": sum(not r["singleton_attainable"] for r in rows),
        "correction": "F64 sigmoid is not surjective onto all F64 probabilities; infeasible singleton inverse intervals must remain distinguishable",
        "rounded_decoder_identity_counterexample_closed": True, "known_wrong_sign_rejected": True, "identity_with_unknown_law_passed": True,
        "capability_evidence": False, "confirmation_records_read": 0, "model_forwards": 0,
        "r2_contract_sha256": hashlib.sha256(source).hexdigest(), "endpoint_checks": rows,
        "cpu_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-wall}
    with Path(sys.argv[1]).open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "endpoint_checks"}))


if __name__ == "__main__":
    main()
