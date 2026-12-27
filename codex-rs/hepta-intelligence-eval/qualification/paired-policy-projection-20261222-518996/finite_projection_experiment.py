"""One finite exact-arithmetic validation, bound to a preregistered source set.

The exhaustive oracle enumerates every normalized integer candidate and tests
the original cross-product constraint, independently of the projection's
clipping/repair logic. This is neither a behavior-policy sample nor an OPE
coverage, power, learning or native-throughput experiment.
"""

import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

from paired_policy_projection import Q32_SCALE
from paired_policy_projection import project_policy

ROOT = Path(__file__).resolve().parent
CURRENT_CASE = {}


def set_case(phase, **values):
    CURRENT_CASE.clear()
    CURRENT_CASE.update({"phase": phase, **values})


def json_value(value):
    if value is None or type(value) in (str, bool, int, float):
        return value
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    return {"python_type": type(value).__name__,
            "fixture_definition": "see the named invalid-input case in the pinned source"}


def exception_context(error):
    """Retain the complete finite input and owned-frame check locations.

    This handles Python exceptions. Forced process termination is reported by
    the original runtime and cannot be relabeled as a mathematical counterexample.
    """
    names = {
        "exhaustive": ("scale", "actions", "behavior", "baseline", "proposal", "bound",
                       "candidate", "actual_distance", "oracle_minimum", "removed", "added", "count"),
        "q32_stress": ("actions", "seed", "name", "behavior", "baseline", "proposal", "bound"),
        "q32_check": ("scale", "behavior", "baseline", "proposal", "bound", "candidate",
                      "removed", "added", "weights", "squares", "total", "index"),
        "invalid_inputs": ("name", "args", "kwargs"),
        "project_policy": ("behavior", "baseline", "proposal", "bound_raw", "scale", "m", "b", "q",
                           "caps", "lower", "upper", "result", "difference", "excess", "index"),
        "_probabilities": ("values", "scale"),
        "normalize_integer_weights": ("weights", "total", "denominator", "values", "indices"),
        "recording_fixture": ("behavior", "baseline", "proposal", "bound", "scale", "candidate"),
    }
    owned = {ROOT / "finite_projection_experiment.py", ROOT / "paired_policy_projection.py"}
    frames = []
    trace = error.__traceback__
    while trace is not None:
        frame = trace.tb_frame
        path = Path(frame.f_code.co_filename).resolve()
        if path in owned:
            source_lines = path.read_text().splitlines()
            label = source_lines[trace.tb_lineno - 1].strip()
            frames.append({"source": path.name, "function": frame.f_code.co_name,
                           "line": trace.tb_lineno, "check_location": label,
                           "locals": {name: json_value(frame.f_locals[name])
                                      for name in names.get(frame.f_code.co_name, ())
                                      if name in frame.f_locals}})
        trace = trace.tb_next
    return {"case": json_value(CURRENT_CASE), "owned_frames": frames,
            "exception_type": type(error).__name__, "message": str(error)}


def recording_fixture():
    """One explicitly induced exception validates the retention mechanism."""
    behavior = baseline = candidate = (1, 3)
    proposal, bound, scale = (4, 0), 1, 4
    set_case("recording_fixture", scale=scale, actions=2, behavior=behavior,
             baseline=baseline, proposal=proposal, bound=bound, candidate=candidate)
    try:
        raise AssertionError("intentional counterexample-recording fixture")
    except AssertionError as error:
        observed = exception_context(error)
    assert observed["case"]["behavior"] == [1, 3]
    assert observed["case"]["baseline"] == [1, 3]
    assert observed["case"]["proposal"] == [4, 0]
    assert observed["case"]["bound"] == 1
    assert observed["case"]["candidate"] == [1, 3]
    assert observed["owned_frames"][-1]["locals"]["candidate"] == [1, 3]
    assert "intentional counterexample-recording fixture" in observed["owned_frames"][-1]["check_location"]
    assert json.loads(json.dumps(observed)) == observed
    CURRENT_CASE.clear()
    return {"status": "PASS_RECORDING_FIXTURE", "intentional_exception_is_not_a_math_failure": True,
            "full_case_and_actual_frame_roundtrip_checked": True}


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def pin(path):
    contents = path.read_bytes()
    return {"bytes": len(contents), "sha256": hashlib.sha256(contents).hexdigest()}


def compositions(total, length):
    if length == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for rest in compositions(total - first, length - 1):
                yield (first,) + rest


def exact_matrix_count(scale, actions):
    supported_pairs = sum(
        math.comb(actions, support) * math.comb(scale - 1, support - 1)
        * math.comb(scale + support - 1, support - 1)
        for support in range(1, min(scale, actions) + 1)
    )
    return supported_pairs * math.comb(scale + actions - 1, actions - 1) * (scale + 1)


def distance(left, right):
    return sum(abs(a - b) for a, b in zip(left, right))


def exhaustive(scale, actions):
    distributions = tuple(compositions(scale, actions))
    count = comparisons = feasible_sets = 0
    maximum_set = 0
    for behavior in distributions:
        for baseline in distributions:
            if any(mu == 0 and old != 0 for mu, old in zip(behavior, baseline)):
                continue
            for bound in range(scale + 1):
                set_case("exhaustive_feasibility", scale=scale, actions=actions,
                         behavior=behavior, baseline=baseline, bound=bound)
                feasible = tuple(c for c in distributions if all(
                    abs(ca - ba) * scale <= bound * mu
                    for ca, ba, mu in zip(c, baseline, behavior)
                ))
                assert baseline in feasible
                feasible_sets += 1
                maximum_set = max(maximum_set, len(feasible))
                for proposal in distributions:
                    candidate = None
                    set_case("exhaustive", scale=scale, actions=actions, behavior=behavior,
                             baseline=baseline, proposal=proposal, bound=bound, case_index=count)
                    candidate = project_policy(behavior, baseline, proposal, bound, scale=scale)
                    CURRENT_CASE["candidate"] = candidate
                    assert candidate in feasible
                    actual_distance = distance(candidate, proposal)
                    oracle_minimum = min(distance(option, proposal) for option in feasible)
                    assert actual_distance == oracle_minimum
                    caps = [bound * mu // scale for mu in behavior]
                    removed = sum(max(0, q - min(scale, b + h))
                                  for q, b, h in zip(proposal, baseline, caps))
                    added = sum(max(0, max(0, b - h) - q)
                                for q, b, h in zip(proposal, baseline, caps))
                    assert actual_distance == 2 * max(removed, added)
                    assert sum(candidate) == scale
                    assert sum(abs(c - b) for c, b in zip(candidate, baseline)) <= bound
                    count += 1
                    comparisons += len(feasible)
    expected = exact_matrix_count(scale, actions)
    assert count == expected
    row = {"scale": scale, "actions": actions, "cases": count,
           "expected_cases": expected, "oracle_distance_comparisons": comparisons,
           "feasible_sets": feasible_sets, "maximum_feasible_set": maximum_set,
           "feasibility_l1_and_value_change_bound_passed": True}
    print(json.dumps({"event": "exhaustive_matrix_complete", **row}), flush=True)
    return row


def normalize_integer_weights(weights, total):
    """Input generator only: largest remainders with fixed index tie order."""
    denominator = sum(weights)
    assert denominator > 0
    values = [weight * total // denominator for weight in weights]
    indices = sorted(range(len(weights)), key=lambda i: (-(weights[i] * total % denominator), i))
    for index in indices[:total - sum(values)]:
        values[index] += 1
    assert sum(values) == total
    return tuple(values)


def deterministic_weights(seed, actions):
    # Deliberately nonrandom functional input generator, not a sampler.
    state = seed
    values = []
    for _ in range(actions):
        state = (1664525 * state + 1013904223) % (1 << 32)
        values.append(state + 1)
    return values


def round_even(numerator, denominator):
    quotient, remainder = divmod(numerator, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
        quotient += 1
    return quotient


def q32_check(behavior, baseline, proposal, bound):
    scale = Q32_SCALE
    candidate = project_policy(behavior, baseline, proposal, bound)
    assert sum(candidate) == scale
    assert all(0 <= value <= scale for value in candidate)
    assert all(abs(c - b) * scale <= bound * mu
               for c, b, mu in zip(candidate, baseline, behavior))
    caps = [bound * mu // scale for mu in behavior]
    removed = sum(max(0, q - min(scale, b + h)) for q, b, h in zip(proposal, baseline, caps))
    added = sum(max(0, max(0, b - h) - q) for q, b, h in zip(proposal, baseline, caps))
    assert distance(candidate, proposal) == 2 * max(removed, added)
    assert distance(candidate, baseline) <= bound
    ess_checked = False
    if behavior == baseline:
        weights = []
        for index, (c, mu) in enumerate(zip(candidate, behavior)):
            if mu == 0:
                assert c == 0
                continue
            weight = round_even(c * scale, mu)
            assert scale - bound <= weight <= scale + bound
            weights.extend([weight] * (1 + index % 5))
        squares, total = sum(w * w for w in weights), sum(weights)
        if squares:
            assert total * total * scale * scale >= len(weights) * squares * (scale * scale - bound * bound)
            ess_checked = True
    return candidate, ess_checked


def q32_stress(plan):
    scale = Q32_SCALE
    count = ess_count = zero_support_cases = 0
    for actions in plan["actions"]:
        for seed in range(1, plan["seeds_per_action_count"] + 1):
            set_case("q32_generation", scale=scale, actions=actions, seed=seed)
            weights = deterministic_weights(seed, actions)
            if seed % 2 == 0:
                weights = [weight if i == 0 or i % 3 else 0 for i, weight in enumerate(weights)]
            behavior = normalize_integer_weights(weights, scale)
            if seed % 2:
                baseline = behavior
            else:
                raw = deterministic_weights(seed + 1000, actions)
                raw = [weight if mu else 0 for weight, mu in zip(raw, behavior)]
                baseline = normalize_integer_weights(raw, scale)
            proposal = normalize_integer_weights(deterministic_weights(seed + 2000, actions), scale)
            for bound in plan["bounds_raw"]:
                set_case("q32_generated", scale=scale, actions=actions, seed=seed, behavior=behavior,
                         baseline=baseline, proposal=proposal, bound=bound)
                _, checked = q32_check(behavior, baseline, proposal, bound)
                count += 1
                ess_count += int(checked)
                zero_support_cases += int(any(mu == 0 for mu in behavior))
    edge_rows = []
    edges = [
        ("tiny_propensity_cannot_move", (1, scale - 1), (1, scale - 1), (scale, 0), scale // 4),
        ("zero_support_proposal", (scale, 0, 0), (scale, 0, 0), (0, scale, 0), scale),
        ("three_action_repair", (scale // 2, scale // 4, scale // 4),
         (scale // 4, scale // 2, scale // 4), (0, 0, scale), scale // 2),
        ("positive_bound_less_than_raw_cell", (1, 1, scale - 2), (1, 1, scale - 2),
         (scale - 2, 1, 1), 1),
        ("maximum_cross_product", (scale,), (scale,), (scale,), scale),
        ("zero_bound", (scale // 2, scale // 2), (0, scale), (scale, 0), 0),
    ]
    for name, behavior, baseline, proposal, bound in edges:
        set_case("q32_edge", name=name, scale=scale, actions=len(behavior), behavior=behavior,
                 baseline=baseline, proposal=proposal, bound=bound)
        candidate, checked = q32_check(behavior, baseline, proposal, bound)
        CURRENT_CASE["candidate"] = candidate
        ess_count += int(checked)
        if name == "tiny_propensity_cannot_move":
            assert candidate == baseline
        if name == "maximum_cross_product":
            assert bound * behavior[0] == 1 << 64
        edge_rows.append({"name": name, "behavior": behavior, "baseline": baseline,
                          "proposal": proposal, "bound_raw": bound, "candidate": candidate})
    assert count == len(plan["actions"]) * plan["seeds_per_action_count"] * len(plan["bounds_raw"])
    return {"deterministic_cases": count, "edge_cases": edge_rows,
            "deterministic_cases_with_zero_support": zero_support_cases,
            "rounded_weight_ess_cases": ess_count,
            "exhaustive_l1_optimality_for_q32_claimed": False,
            "algebraic_l1_formula_checked": True,
            "sampled_behavior_or_rewards": False}


def invalid_inputs():
    scale = Q32_SCALE
    valid = ((scale // 2, scale // 2),) * 3 + (scale // 4,)
    examples = [
        ("sum_one_raw_short", ((scale // 2, scale // 2 - 1), *valid[1:]), {}),
        ("sum_one_raw_long", ((scale // 2, scale // 2 + 1), *valid[1:]), {}),
        ("negative_probability", ((-1, scale + 1), *valid[1:]), {}),
        ("boolean_probability", ((False, scale), *valid[1:]), {}),
        ("boolean_bound", (*valid[:3], True), {}),
        ("negative_bound", (*valid[:3], -1), {}),
        ("bound_above_one", (*valid[:3], scale + 1), {}),
        ("missing_action", (valid[0], (scale,), valid[2], valid[3]), {}),
        ("unsupported_baseline", ((scale, 0), (0, scale), (scale, 0), valid[3]), {}),
        ("empty_distribution", ((), (), (), 0), {}),
        ("too_many_actions", ((scale,) + (0,) * 128,) * 3 + (0,), {}),
        ("non_dyadic_scale", valid, {"scale": 3}),
        ("non_vector", (iter(valid[0]), *valid[1:]), {}),
    ]
    names = []
    for name, args, kwargs in examples:
        set_case("invalid_input", name=name, args=json_value(args), kwargs=kwargs)
        try:
            project_policy(*args, **kwargs)
        except ValueError:
            names.append(name)
        else:
            raise AssertionError("invalid input accepted: " + name)
    return names


def main():
    if not __debug__:
        raise RuntimeError("finite validation requires enabled Python assertions")
    prereg_path = ROOT / "preregistration-v2.json"
    prereg_bytes = prereg_path.read_bytes()
    prereg = json.loads(prereg_bytes)
    assert prereg["schema"] == "paired-policy-projection-finite-preregistration-v2"
    for row in prereg["source_files"]:
        assert pin(ROOT / row["path"]) == {"bytes": row["bytes"], "sha256": row["sha256"]}
    assert prereg["expected_exhaustive_cases"] == 528163
    assert sum(exact_matrix_count(q, k) for q, k in prereg["exhaustive_matrix"]) == 528163
    output = ROOT / "run-v2"
    output.mkdir(exist_ok=False)
    started = time.monotonic_ns()
    write_new(output / "started.json", {
        "schema": "paired-projection-start-v2", "unix_ns": time.time_ns(),
        "monotonic_ns": started, "preregistration_sha256": hashlib.sha256(prereg_bytes).hexdigest(),
        "python": sys.version, "platform": platform.platform(),
        "launch_is_not_completion": True,
    })
    try:
        recording = recording_fixture()
        rejected = invalid_inputs()
        matrices = [exhaustive(q, k) for q, k in prereg["exhaustive_matrix"]]
        stress = q32_stress(prereg["q32_stress"])
        assert sum(row["cases"] for row in matrices) == prereg["expected_exhaustive_cases"]
        for row in prereg["source_files"]:
            assert pin(ROOT / row["path"]) == {"bytes": row["bytes"], "sha256": row["sha256"]}
        assert prereg_path.read_bytes() == prereg_bytes
        result = {
            "schema": "paired-policy-projection-finite-result-v2", "status": "PASS_FINITE_EXACT_ARITHMETIC",
            "preregistration_sha256": hashlib.sha256(prereg_bytes).hexdigest(),
            "source_files": prereg["source_files"], "matrices": matrices,
            "exhaustive_cases": sum(row["cases"] for row in matrices),
            "oracle_distance_comparisons": sum(row["oracle_distance_comparisons"] for row in matrices),
            "q32_stress": stress, "invalid_inputs_rejected": rejected,
            "counterexample_recording_fixture": recording,
            "first_exception_context_capture_configured": True,
            "duration_ns": time.monotonic_ns() - started,
            "source_and_preregistration_unchanged": True,
            "actual_sampling_or_model_quality_measured": False,
            "native_product_integration": False, "authority_or_risk_budget_created": False,
        }
        write_new(output / "result.json", result)
        print(json.dumps({"event": "complete", "status": result["status"],
                          "exhaustive_cases": result["exhaustive_cases"],
                          "oracle_distance_comparisons": result["oracle_distance_comparisons"],
                          "q32_cases": stress["deterministic_cases"] + len(stress["edge_cases"]),
                          "invalid_inputs_rejected": len(rejected),
                          "result": pin(output / "result.json")}), flush=True)
    except BaseException as error:
        write_new(output / "failure.json", {"schema": "paired-policy-projection-finite-failure-v2",
                                            "status": "FAILED_PYTHON_EXCEPTION",
                                            "type": type(error).__name__, "message": str(error),
                                            "duration_ns": time.monotonic_ns() - started,
                                            "counterexample": exception_context(error),
                                            "preregistration_sha256": hashlib.sha256(prereg_bytes).hexdigest()})
        raise


if __name__ == "__main__":
    main()
