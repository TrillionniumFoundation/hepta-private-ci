"""Exact same-law, same-cost comparison with a three-observation controller."""

import argparse
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import time
import traceback

from .arbitrary_prior import ArbitraryPriorStoppingField, LoadedArbitraryPriorHead
from .arbitrary_reference import exhaustive_optimum, posterior, stop_value
from .field import pair


def finite_horizon(prior, accuracy, cost, horizon):
    """Backward finite-horizon recursion; no production compiler calls."""
    @lru_cache(None)
    def value(index, remaining):
        q = posterior(prior, accuracy, index)
        terminal = max(q, 1 - q)
        if remaining == 0:
            return terminal, F(0), terminal
        a = q*accuracy + (1 - q)*(1 - accuracy)
        left = value(index - 1, remaining - 1)
        right = value(index + 1, remaining - 1)
        observed = -cost + (1 - a)*left[0] + a*right[0]
        if observed <= terminal:
            return terminal, F(0), terminal
        return (observed, 1 + (1 - a)*left[1] + a*right[1],
                (1 - a)*left[2] + a*right[2])
    return value(0, horizon)


def run(protocol_path, output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    protocol_identity = hashlib.sha256(protocol_bytes).hexdigest()
    source_root = Path(__file__).resolve().parent
    sources = {}
    for name in ("field.py", "arbitrary_solver.py", "arbitrary_prior.py",
                 "arbitrary_reference.py", "qualify_arbitrary_comparison.py"):
        data = (source_root/name).read_bytes()
        (output/name).write_bytes(data)
        sources[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    (output/"COMPARISON_PROTOCOL.json").write_bytes(protocol_bytes)
    result = dict(schema="hepta.arbitrary-prior-same-objective-comparison.v1",
        protocol_sha256=protocol_identity, sources=sources, cases=[], status="running",
        checks=[], new_external_samples=0, provider_calls=0, native_calls=0,
        independent_evaluation_claimed=False, production_adoption=False)
    def check(name, okay):
        result["checks"].append(dict(name=name, passed=bool(okay)))
        if not okay:
            raise AssertionError(name)
    try:
        p, c = F(*protocol["accuracy"]), F(*protocol["cost"])
        horizon = protocol["baseline_observation_limit"]
        for case, pp in enumerate(protocol["priors"]):
            b = F(*pp)
            field = ArbitraryPriorStoppingField(b, p, c)
            payload = field.dumps()
            destination = output/f"HEAD_{case:02d}.json"
            destination.write_bytes(payload)
            decoded = json.loads(destination.read_bytes())
            head = LoadedArbitraryPriorHead(destination.read_bytes())
            actual = head.forward(head.initial_state)
            candidate_value = actual["value"]
            candidate_steps = F(*decoded["expected_steps"][head.initial_state])
            candidate_success = F(*decoded["success_probability"][head.initial_state])
            baseline_value, baseline_steps, baseline_success = finite_horizon(b, p, c, horizon)
            reference = exhaustive_optimum(b, p, c, protocol["exhaustive_state_limit"])
            if 0 in reference["indices"]:
                row = reference["indices"].index(0)
                reference_value, reference_steps = reference["values"][row], reference["expected_steps"][row]
            else:
                reference_value, reference_steps = max(b, 1 - b), F(0)
            check(f"case-{case}/exhaustive-value", candidate_value == reference_value)
            check(f"case-{case}/exhaustive-time", candidate_steps == reference_steps)
            check(f"case-{case}/same-prior-law-cost", decoded["task"]["initial_belief"] == pp
                  and decoded["task"]["emission_correct"] == protocol["accuracy"]
                  and decoded["task"]["observation_cost"] == protocol["cost"])
            check(f"case-{case}/baseline-cost", baseline_value == baseline_success - c*baseline_steps)
            check(f"case-{case}/candidate-cost", candidate_value == candidate_success - c*candidate_steps)
            check(f"case-{case}/nonnegative-gain", candidate_value >= baseline_value)
            check(f"case-{case}/external-cost-scope", protocol["external_costs_complete"] is False)
            result["cases"].append(dict(prior=pp, accuracy=pair(p), cost=pair(c),
                baseline_value=pair(baseline_value), candidate_value=pair(candidate_value),
                exact_gain=pair(candidate_value - baseline_value),
                baseline_expected_observations=pair(baseline_steps),
                candidate_expected_observations=pair(candidate_steps),
                baseline_success=pair(baseline_success), candidate_success=pair(candidate_success),
                artifact=destination.name, artifact_bytes=len(payload),
                artifact_sha256=hashlib.sha256(payload).hexdigest(),
                exhaustive_policies=reference["enumerated_policies"],
                interior_states=len(reference["indices"])))
        half = next(row for row in result["cases"] if row["prior"] == [1, 2])
        check("existing-half-baseline", F(*half["baseline_value"]) == F(413, 512))
        check("existing-half-candidate", F(*half["candidate_value"]) == F(393, 448))
        check("existing-half-gain", F(*half["exact_gain"]) == F(253, 3584))
        for name, entry in sources.items():
            check("source-unchanged-"+name,
                  hashlib.sha256((source_root/name).read_bytes()).hexdigest() == entry["sha256"])
        result["status"] = "passed"
    except Exception as error:
        result["status"] = "failed"
        result["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    result["passed_checks"] = sum(x["passed"] for x in result["checks"])
    result["check_count"] = len(result["checks"])
    result["exhaustive_policies"] = sum(x["exhaustive_policies"] for x in result["cases"])
    result["elapsed_seconds_before_result_write"] = time.perf_counter() - started
    (output/"COMPARISON_RESULT.json").write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("sources", "checks")}, ensure_ascii=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    raise SystemExit(run(options.protocol, options.output))
