"""Numerical checks on synthetic arrays only; no Hepta inputs are evaluated."""
import ast
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "frozen_v2/source/train_b49_adam.py"
START_CPU = time.process_time()
START_WALL = time.monotonic()


def require(value, message):
    if not value:
        raise AssertionError(message)


def extract_definitions(names):
    tree = ast.parse(SOURCE.read_bytes(), str(SOURCE))
    selected = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    require({node.name for node in selected} == names, "all original definitions located")
    return compile(ast.Module(body=selected, type_ignores=[]), str(SOURCE), "exec")


def main():
    import math
    count = defaultdict(int)
    namespace = {
        "F": Fraction, "math": math, "np": np, "need": require, "P": 5,
        "COUNTS": count, "budget": lambda: None,
        "tick": lambda: (time.process_time(), time.monotonic()), "add_cost": lambda *args: None,
    }
    exec(extract_definitions({"fraction_float", "downward", "upward", "Projector", "objective"}), namespace)
    objective = namespace["objective"]
    h = np.arange(245, dtype=np.float64).reshape(5, 49) / 150 - .5
    b = np.linspace(-.002, .003, 49)
    q = np.array([[0, .2, -.1, .4], [0, -.2, .3, .1], [0, .1, .2, -.1], [0, .2, .7, -.1], [0, .3, .2, .4]])
    mask = np.array([[1, 1, 0, 1, 1, 0], [1, 1, 1, 0, 1, 1], [1, 1, 0, 0, 1, 1], [0, 1, 1, 1, 0, 1], [1, 0, 1, 1, 1, 0]], dtype=bool)
    labels = np.array([1, 4, 5, 3, 0])
    loss, gradient = objective(np, b, h, q, mask, labels, True)
    finite_diff = np.zeros(49)
    epsilon = 1e-6
    for j in range(49):
        plus = b.copy(); minus = b.copy()
        plus[j] += epsilon; minus[j] -= epsilon
        finite_diff[j] = (objective(np, plus, h, q, mask, labels, False)[0] - objective(np, minus, h, q, mask, labels, False)[0]) / (2 * epsilon)
    gradient_error = float(np.max(np.abs(gradient-finite_diff)))
    require(gradient_error < 1e-8, "analytic masked CE gradient agrees with finite differences")
    saturated_h = np.zeros((5, 49)); saturated_h[:, 0] = 1
    saturated_b = np.zeros(49); saturated_b[0] = -701
    _, saturated_gradient = objective(np, saturated_b, saturated_h, q, mask, labels, True)
    require(np.array_equal(saturated_gradient, np.zeros(49)), "clipped region derivative is zero")
    cases = []
    for name, low, radius, expected, degenerate in (
        ("interior_circle", 0, Fraction(1), [2**-.5, 2**-.5], False),
        ("center_outside_box", 1, Fraction(2), [1, 1], False),
        ("degenerate_tangent", 1, Fraction(1), [1, 0], True),
    ):
        center = [Fraction(0)] * 49
        lo = [Fraction(low), Fraction(0)] + [Fraction(0)] * 47
        hi = [Fraction(3), Fraction(3)] + [Fraction(0)] * 47
        nearest = tuple(max(min(c, u), l) for c, l, u in zip(center, lo, hi))
        geometry = {"c": tuple(center), "l": tuple(lo), "u": tuple(hi), "r2": radius, "nearest": nearest, "degenerate_unique_point": degenerate}
        projector = namespace["Projector"](np, geometry)
        proposal = np.zeros(49); proposal[:2] = 2
        answer = projector(proposal)
        error = float(np.max(np.abs(answer[:2]-expected)))
        require(error < 5e-15, "known projection optimum " + name)
        require(np.all(answer[2:] == 0), "fixed dimensions remain zero")
        cases.append({"name": name, "max_absolute_error": error, "coordinates": answer[:2].tolist()})
    result = {
        "schema": "hepta.b49-independent-synthetic-numeric-review.v1",
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "model_inputs_read": False, "checkpoint_reads": 0, "actual_model_heads": 0,
        "actual_checkpoint_updates": 0, "actual_training_data_gradients": 0,
        "synthetic_shape": [5, 49], "synthetic_loss": loss,
        "gradient_max_absolute_finite_difference_error": gradient_error,
        "clipped_region_zero_gradient": True, "known_projection_cases": cases,
        "synthetic_function_counters": dict(count), "passed": True,
        "cpu_seconds": time.process_time()-START_CPU,
        "wall_seconds": time.monotonic()-START_WALL,
    }
    output = ROOT / "INDEPENDENT_NUMERIC_REVIEW.json"
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
