#!/usr/bin/env python3
"""Review controls for the solver comparison; synthetic, no native execution."""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import warnings


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scalar_reference(value, q):
    """Independent Python-integer rounding/range reference, with no int64 cast."""
    scaled = float(value) * q
    if not math.isfinite(scaled):
        raise ValueError("non-finite parameter")
    magnitude = math.floor(abs(scaled) + 0.5)
    if magnitude > 8 * q:
        raise ValueError("Q24 parameter domain")
    return -magnitude if scaled < 0 else magnitude


def observe(module, value):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            raw = module.freeze(module.np.asarray([[value]], dtype=module.np.float64))
            result = {"accepted": True, "raw": int(raw[0, 0]),
                      "within_raw_domain_using_python_int": abs(int(raw[0, 0])) <= 8 * module.Q}
        except ValueError as error:
            result = {"accepted": False, "error": str(error)}
        result["warnings"] = [str(item.message) for item in seen]
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).with_name("SOLVER_REVIEW_CONTROLS.json"))
    args = parser.parse_args()
    sources = {"v1": args.directory / "epoch_solver_budget_v1.py",
               "reviewed": args.directory / "epoch_solver_budget.py"}
    old, new = (load(sources[key], "solver_review_" + key) for key in ("v1", "reviewed"))
    cases = []
    for value in (1e12, -1e12, 8.0, 8 + 0.5 / new.Q, float("nan"), float("inf")):
        try:
            expected = {"accepted": True, "raw": scalar_reference(value, new.Q)}
        except ValueError as error:
            expected = {"accepted": False, "error": str(error)}
        previous, current = observe(old, value), observe(new, value)
        assert all(current[key] == result for key, result in expected.items())
        cases.append({"value": str(value), "independent_reference": expected,
                      "v1": previous, "reviewed": current})
    assert all(cases[index]["v1"]["accepted"] and not cases[index]["reviewed"]["accepted"]
               for index in (0, 1))

    # Dyadic inputs and a dyadic probe permit an exact binary64 equality check
    # here: both expressions are sums of small exactly representable dyadics.
    # This validates that the new method optimizes the same fixed quadratic.
    gradient_checks = 0
    for seed in (481001, 481002, 481003, 481004):
        x_raw, y_raw, _, _ = new.data(seed)
        gram = new.np.zeros((new.P, new.P), dtype=new.np.int64)
        rhs = new.np.zeros((new.P, new.K), dtype=new.np.int64)
        w = (new.np.arange(new.P * new.K).reshape(new.P, new.K) % 17 - 8) / 16
        for n in range(new.BATCH, 513, new.BATCH):
            xx, yy = x_raw[n - new.BATCH:n], y_raw[n - new.BATCH:n]
            gram += xx.T @ xx
            rhs += xx.T @ yy
            h = gram / new.Q**2 + new.RIDGE * new.np.eye(new.P)
            b = rhs / new.Q**2
            x, y = x_raw[:n] / new.Q, y_raw[:n] / new.Q
            assert new.np.array_equal(h @ w - b, x.T @ (x @ w - y) + new.RIDGE * w)
            gradient_checks += 1

    receipt = json.loads((args.directory / "EPOCH_SOLVER_BUDGET_WITH_MOMENT_GRADIENT.json").read_text())
    prior = json.loads((args.directory / "EPOCH_SOLVER_BUDGET.json").read_text())
    assert receipt["source_sha256"] == hashlib.sha256(sources["reviewed"].read_bytes()).hexdigest()
    assert prior["source_sha256"] == hashlib.sha256(sources["v1"].read_bytes()).hexdigest()
    previous_runs = {(row["seed"], row["method"]): row for row in prior["results"]}
    preserved = 0
    for row in receipt["results"]:
        previous = previous_runs.get((row["seed"], row["method"]))
        if previous is None:
            continue
        for before, after in zip(previous["epochs"], row["epochs"]):
            assert {k: v for k, v in before.items() if k != "elapsed_ns"} == {
                k: v for k, v in after.items() if k != "elapsed_ns"}
            preserved += 1
    assert preserved == 256
    preprocessing = new.BATCH * (new.P**2 + new.P * new.K)
    per_step = new.P**2 * new.K + 16 * new.P * new.K
    steps = (new.PRODUCT_BUDGET - preprocessing) // per_step
    products = preprocessing + steps * per_step
    for row in receipt["results"]:
        if row["method"] == "moments_accelerated_gradient_free_spectrum":
            assert all(epoch["solver_steps"] == steps and epoch["dominant_products"] == products
                       for epoch in row["epochs"])
    assert products <= new.PRODUCT_BUDGET
    result = {"status": "all bounded review controls passed",
              "source_sha256": {key: hashlib.sha256(path.read_bytes()).hexdigest()
                                for key, path in sources.items()},
              "freeze_cases": cases, "dyadic_gradient_equalities": gradient_checks,
              "preserved_v1_epoch_results_excluding_timing": preserved,
              "moment_gradient_budget": {"moment_update_products_per_epoch": preprocessing,
                                         "per_step_products": per_step, "steps": steps,
                                         "used_products": products, "cap": new.PRODUCT_BUDGET},
              "free_spectrum_scope": "Exact spectrum is outside every method clock and product proxy; both accelerated methods receive it for free.",
              "optimizer_state_scope": receipt["optimizer_state_scope"],
              "native_rust_executed": False}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "freeze_cases"}, indent=2))


if __name__ == "__main__":
    main()
