"""Quantize visible continuation scores and prepare exact HIA gate workloads.

This module never fits a head or executes a refiner. All float linear heads
remain in NumPy; HIA receives six unsigned scalars and returns STOP/T/I.
"""
import argparse
import hashlib
import json
from pathlib import Path

SCALE = 1 << 24
OFFSET = 1 << 31
MAX_U32 = (1 << 32) - 1
ACTIONS = ("STOP", "T", "I")


def quantize(value):
    """Round to nearest, ties to even; reject out-of-range values, never clip."""
    import math
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Nonfinite continuation score")
    encoded = round(value * SCALE) + OFFSET
    if not 0 <= encoded <= MAX_U32:
        raise ValueError("Continuation score exceeds the explicit Q24/u32 range")
    return encoded


def integer_reference(score_t, score_i, threshold, remaining, state, width):
    """Independent readable integer oracle, matching the declared gate contract."""
    values = (score_t, score_i, threshold, remaining, state, width)
    if any(not isinstance(x, int) or isinstance(x, bool) or not 0 <= x <= MAX_U32 for x in values):
        raise ValueError("The gate ABI accepts six u32 values")
    if width not in (90, 100) or remaining > 18000:
        return 0
    reserve = width if state == 0 else 0
    legal = {1: state in (0, 2) and remaining >= 3200 + reserve,
             2: state in (0, 1) and remaining >= 4928 + reserve}
    best, best_score = 0, threshold
    for action, score in ((1, score_t), (2, score_i)):
        if legal[action] and score > best_score:
            best, best_score = action, score
    return best


def from_rollouts(result_dir):
    """Return every actually visited dynamic decision, without reading targets."""
    result_dir = Path(result_dir)
    policies_path = result_dir / "policies.json"
    policies = json.loads(policies_path.read_text())
    seal = json.loads((result_dir / "SELECTION_FIXED_BEFORE_TEST.json").read_text())
    if hashlib.sha256(policies_path.read_bytes()).hexdigest() != seal["policies_sha256"]:
        raise ValueError("Selected policy bytes differ from the experiment seal")
    cases, rows = [], []
    source_hashes = {policies_path.name: hashlib.sha256(policies_path.read_bytes()).hexdigest()}
    for seed in (1103, 2207, 3301):
        policy = policies[str(seed)]["policies"]["100"]
        width, margin = int(policy["width"]), float(policy["margin"])
        path = result_dir / f"rollouts_{seed}.json"
        source_hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        for rollout in json.loads(path.read_text())["dynamic"]:
            if not 1 <= len(rollout["trace"]) <= 2:
                raise ValueError("The frozen policy has one or two control calls")
            state = 0
            inferred_route = ""
            control_macs = 0
            tracked_spent = 5792
            for depth, decision in enumerate(rollout["trace"]):
                if int(decision["spent_before"]) != tracked_spent:
                    raise ValueError("Control trace is not a continuous cost ledger")
                scores = decision["scores"]
                if state == 0 and len(scores) == 2:
                    st, si = map(float, scores)
                elif state == 1 and len(scores) == 1:
                    st, si = margin, float(scores[0])
                elif state == 2 and len(scores) == 1:
                    st, si = float(scores[0]), margin
                else:
                    raise ValueError("Unexpected reached state or score arity")
                controller = width * (2 if state == 0 else 1)
                if int(decision["controller_macs"]) != controller:
                    raise ValueError("Rollout control MACs differ from the frozen policy")
                remaining = 18000 - int(decision["spent_before"]) - controller
                arguments = [quantize(st), quantize(si), quantize(margin), remaining, state, width]
                expected = ACTIONS.index(decision["action"])
                actual = integer_reference(*arguments)
                row = {"seed": seed, "id": rollout["id"], "depth": depth,
                       "state": state, "scores": scores, "margin": margin,
                       "arguments": arguments, "float_action": expected,
                       "integer_action": actual, "quantized_action_matches": actual == expected,
                       "score_threshold_distance": min(abs(s - margin) for s in scores)}
                rows.append(row)
                cases.append({"function": "choose", "arguments": arguments,
                              "expected": {"status": "returned", "values": [actual]}})
                control_macs += controller
                tracked_spent += controller
                if expected:
                    inferred_route += ACTIONS[expected]
                    tracked_spent += 3200 if expected == 1 else 4928
                    state = expected if state == 0 else 3
                elif depth != len(rollout["trace"]) - 1:
                    raise ValueError("STOP is followed by another control call")
            expected_macs = 5792 + 3200 * ("T" in inferred_route) + 4928 * ("I" in inferred_route) + control_macs
            if (inferred_route != rollout["route"] or expected_macs != rollout["macs"]
                    or tracked_spent != expected_macs):
                raise ValueError("Route or resource ledger does not match its actual trace")
    return cases, {"source_sha256": source_hashes, "decision_count": len(rows),
                   "mismatches": sum(not x["quantized_action_matches"] for x in rows),
                   "q24_step": 1 / SCALE, "maximum_rounding_error": 0.5 / SCALE,
                   "rows": rows, "targets_read": False}


def write_workloads(cases, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for offset in range(0, len(cases), 512):
        workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases[offset:offset + 512],
                    "warmup_iterations": 0, "repetitions": 1}
        (output / f"workload_{offset // 512:02d}.json").write_text(json.dumps(workload, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases, report = from_rollouts(args.results)
    write_workloads(cases, args.output)
    (args.output / "trace_mapping.json").write_text(json.dumps(report, indent=2) + "\n")
    if report["mismatches"]:
        raise SystemExit("Quantization changed an actual action; do not claim policy equivalence")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, sort_keys=True))
