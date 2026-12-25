#!/usr/bin/env python3
"""Bridge an existing exact finite NDU controller to the retained HIA selector.

This is a post-development integration check on the already published finite
model. It makes no natural-media, learned-value, or performance claim. The
original reference module is imported; its evidence-writing main is not called.
"""
import argparse
import ctypes
import datetime
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time


REFERENCE_SHA = "2e432321e601a66a74fb6bcda6e79376c72ad8f82e9dc18f1e3f46e1607205c5"
REFERENCE_RESULT_SHA = "5bf91c878f52249f31eead05341a87803998cc131e21ac5df5c53abbf757e9a3"
IMAGE_SHA = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
SCALE = 2 ** 16
UPPER_MOMENT = Fraction(2)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def action_index(action):
    if action == "stop":
        return 0
    if action in ("generate_text", "refine_text"):
        return 1
    if action in ("generate_audio", "refine_audio"):
        return 2
    raise ValueError(action)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = Path(__file__).resolve().parent
    studies = root.parent
    reference_path = studies / "conditional_bridge_20261219/check_dynamic_portfolio.py"
    prior_result = studies / "conditional_bridge_20261219/dynamic_portfolio_checks.json"
    image = studies / "hia_portfolio_kernel_20261220/originals/native_image.elf.bin"
    assert identity(reference_path)["sha256"] == REFERENCE_SHA
    assert identity(image)["sha256"] == IMAGE_SHA
    prior_identity = identity(prior_result)
    assert prior_identity["sha256"] == REFERENCE_RESULT_SHA
    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    assert ctypes.sizeof(ctypes.c_void_p) == 8
    specification = importlib.util.spec_from_file_location("retained_dynamic_portfolio", reference_path)
    reference = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(reference)
    states = sorted(reference.reachable_states(reference.ROOT), reverse=True)
    assert reference.ROOT == (3, -1, -1) and len(states) == 17
    assert reference.COST_FACTOR == Fraction(5, 4)
    # Rewards are nonnegative and at most three calls remain. Hence every
    # admissible action moment is <= (5/4)^3 < 2, including continuation costs.
    assert reference.COST_FACTOR ** reference.ROOT[0] < UPPER_MOMENT
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    library = ctypes.CDLL(str(image))
    choose = library.choose
    choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
    choose.restype = ctypes.c_uint32
    policy, rows = {}, []
    maximum_error = Fraction(0)
    positive_gaps = []
    for state in states:
        menu = reference.actions(state)
        moments = {
            action: reference.terminal(state) if action == "stop" else
            reference.COST_FACTOR * sum(
                probability * reference.optimal(successor)[0]
                for probability, successor in reference.kernel(state, action))
            for action in menu
        }
        encoded, words = {}, [0] * 4
        allowed = 0
        minimum = min(moments.values())
        expected = min(menu, key=lambda action: (moments[action], action_index(action)))
        for action, moment in moments.items():
            assert Fraction(0) <= moment <= UPPER_MOMENT
            shifted = UPPER_MOMENT - moment
            scaled = SCALE * shifted
            raw = scaled.numerator // scaled.denominator
            error = shifted - Fraction(raw, SCALE)
            assert 0 <= raw < 2 ** 32 and 0 <= error < Fraction(1, SCALE)
            maximum_error = max(maximum_error, error)
            index = action_index(action)
            cost = 0 if action == "stop" else 1
            assert cost <= state[0]
            words[index] = raw * (2 ** 32) + cost
            allowed += 2 ** index
            encoded[action] = {"index": index, "moment": str(moment), "raw_q16": raw,
                               "known_budget_cost": cost, "quantization_error": str(error)}
            if moment > minimum:
                positive_gaps.append(moment - minimum)
        actual_index = int(choose(state[0], allowed, *words))
        index_to_action = {action_index(action): action for action in menu}
        actual_action = index_to_action.get(actual_index)
        if actual_action is not None:
            policy[state] = actual_action
        enumerated_minimum = min(reference.all_plan_values(state))
        gap = min((moment - minimum for moment in moments.values() if moment > minimum), default=None)
        rows.append({
            "state": list(state), "allowed_mask": allowed, "packed_words": words,
            "choices": encoded, "native_index": actual_index, "native_action": actual_action,
            "exact_action": expected, "exact_moment": str(minimum),
            "enumerated_minimum": str(enumerated_minimum),
            "minimum_positive_gap": None if gap is None else str(gap),
            "conservative_two_quantum_margin": gap is None or gap > Fraction(2, SCALE),
            "passed": actual_action == expected and minimum == enumerated_minimum,
        })
    all_plans = reference.all_plan_values(reference.ROOT)
    exact_root, _ = reference.optimal(reference.ROOT)
    if len(policy) == len(states):
        native_root, expected_calls = reference.evaluate_policy(reference.ROOT, policy.__getitem__)
    else:
        native_root, expected_calls = None, None
    elapsed_wall = time.perf_counter() - started_wall
    elapsed_cpu = time.process_time() - started_cpu
    assert identity(prior_result) == prior_identity, "Original reference evidence changed"
    result = {
        "schema": "hepta.ndu.hia-finite-portfolio-bridge.v1",
        "scope": "Fixed known synthetic joint kernel; exact Python value computation and Q16 host encoding, actual retained HIA native choice; no neural inference, natural media, deployment, or speedup claim.",
        "observed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": identity(Path(__file__)), "plan": identity(root / "PLAN.json"),
        "reference_source": identity(reference_path), "prior_reference_result": prior_identity,
        "native_image": identity(image),
        "environment": {"system": platform.system(), "machine": platform.machine(),
                        "python": platform.python_version(), "libc": list(platform.libc_ver())},
        "quantizer": {"raw_value": "floor(65536 * (2 - action_exponential_moment))",
                      "scale": SCALE, "upper_moment": str(UPPER_MOMENT),
                      "maximum_exact_error": str(maximum_error),
                      "minimum_positive_exact_gap": str(min(positive_gaps)) if positive_gaps else None},
        "reachable_states": len(states), "native_calls": len(rows),
        "complete_root_plans": len(all_plans), "root_exact_exponential_value": str(exact_root),
        "root_enumerated_minimum": str(min(all_plans)),
        "root_native_policy_exponential_value": None if native_root is None else str(native_root),
        "root_native_policy_ce": None if native_root is None else -math.log(float(native_root)),
        "root_native_expected_generation_actions": None if expected_calls is None else str(expected_calls),
        "all_state_choices_match": all(row["passed"] for row in rows),
        "all_state_quantization_margins_hold": all(row["conservative_two_quantum_margin"] for row in rows),
        "passed": all(row["passed"] for row in rows) and native_root == exact_root == min(all_plans),
        "whole_bridge_wall_seconds": elapsed_wall, "whole_bridge_cpu_seconds": elapsed_cpu,
        "rows": rows,
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(json.dumps({key: result[key] for key in ("schema", "reachable_states", "native_calls", "complete_root_plans", "root_native_policy_exponential_value", "all_state_choices_match", "all_state_quantization_margins_hold", "passed")}, sort_keys=True))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
