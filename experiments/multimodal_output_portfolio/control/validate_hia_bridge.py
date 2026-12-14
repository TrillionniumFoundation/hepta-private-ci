"""Validate finite Bellman values -> Q32 scores -> HIA native action selection.

This executes the HIA-emitted scalar control kernel, not neural tensor kernels.
The model computes continuation values in Python. Completed actions are masked
by an unaffordable cost; the finite model's <=32 budget makes this representable.
"""

import argparse
import ctypes
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import time

from finite_control import Model, Solver, State

SCALE = 2**32
NATIVE_SHA = "da0d699f7f4bd631939c30377a4fcdcdda09a09d9d6b7aaa594d618e5feb771a"


def validate(library):
    library = Path(library).resolve()
    if sha256(library.read_bytes()).hexdigest() != NATIVE_SHA:
        raise ValueError("native bytes differ from the frozen live HIA build")
    native = ctypes.CDLL(str(library)).select_action
    native.argtypes = [ctypes.c_uint64] * 6 + [ctypes.c_int64] * 5
    native.restype = ctypes.c_int64
    start = time.perf_counter()
    rows = []
    for context, probabilities in (
        ("balanced", (0.8, 0.8, 0.8, 0.8)),
        ("unequal", (0.95, 0.85, 0.65, 0.55)),
        ("difficult_video", (0.9, 0.9, 0.9, 0.3)),
    ):
        for joint in (0.0, 0.75):
            model = replace(Model(probabilities, (1, 1, 1, 1)), joint_weight=joint)
            solver = Solver(model)
            initial = State((0, 0, 0, 0), 7)
            solver.solve(initial)
            visited = set()
            maximum_regret = 0.0
            float_action_disagreements = 0

            def native_policy(state):
                legal = model.legal(state)
                values = {a: solver.action_value(state, a, lambda s: solver.solve(s)[1])
                          for a in legal}
                scores = {a: round(v * SCALE) for a, v in values.items()}
                costs = [model.costs[i] if i in legal else state.remaining + 1 for i in range(4)]
                selected = int(native(state.remaining, model.decode_cost, *costs,
                                      scores[-1], *(scores.get(i, 0) for i in range(4))))
                if selected not in legal:
                    raise AssertionError("native selector admitted an infeasible action")
                expected = max(legal, key=lambda a: scores[a])
                if selected != expected:
                    raise AssertionError("native selector differs from quantized oracle")
                return selected, values

            def visit(state):
                nonlocal maximum_regret, float_action_disagreements
                if state in visited:
                    return
                visited.add(state)
                selected, values = native_policy(state)
                regret = max(values.values()) - values[selected]
                if regret > 1 / SCALE + 1e-12:
                    raise AssertionError("one-step quantization regret exceeded its bound")
                maximum_regret = max(maximum_regret, regret)
                float_action_disagreements += int(selected != solver.solve(state)[0])
                for action in model.legal(state):
                    if action != -1:
                        for probability, successor in model.transitions(state, action):
                            if probability > 0:
                                visit(successor)

            visit(initial)
            value = solver.evaluate(initial, lambda s: native_policy(s)[0])
            gap = solver.solve(initial)[1] - value
            if gap > 6 / SCALE + 1e-12:
                raise AssertionError("policy value gap exceeded finite-horizon bound")
            rows.append({"context": context, "joint_weight": joint,
                         "reachable_states_checked": len(visited),
                         "quantized_action_mismatches": 0,
                         "floating_tie_or_near_tie_action_disagreements": float_action_disagreements,
                         "maximum_one_step_true_value_regret": maximum_regret,
                         "native_policy_utility": value,
                         "unquantized_optimal_utility": solver.solve(initial)[1],
                         "initial_utility_gap": gap})
    return {"schema": "hepta.output-control.hia-bellman-bridge.v1",
            "native_sha256": NATIVE_SHA, "quantization_scale": SCALE,
            "score_error_bound": 0.5 / SCALE,
            "one_step_regret_bound": 1 / SCALE,
            "horizon_regret_bound": 6 / SCALE,
            "scope": "known finite model, identical legal actions, no neural critic or real data",
            "controller_value_computation": "Python Bellman; HIA executes feasible integer argmax",
            "completed_states": sum(row["reachable_states_checked"] for row in rows),
            "elapsed_seconds": time.perf_counter() - start, "results": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = validate(args.library)
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
