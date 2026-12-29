"""Frozen synthetic qualification of complete controlled-QVI joint learning."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback
import numpy as np
import controlled_qvi as model
from controlled_adjoint import gradients
from controlled_objective import evaluate, static_bypass_candidates
from qualification_support import (fixture, zero_direction, normalize, directional, loss,
                                   replay_and_atoms, STEPS)
from qualification_negatives import omitted_chain_checks, synthetic_descent
from physics import q, QVI_SHA256


def counted_sweep(parameters, observed, labels, targets, mean):
    names = ("initial_state", "step", "pullback", "initial_pullback")
    original = {name: getattr(q, name) for name in names}
    counts = {name: 0 for name in names}
    counts["tick_examples"] = 0

    def wrapper(name):
        def wrapped(*args, **kwargs):
            counts[name] += 1
            if name == "step":
                counts["tick_examples"] += len(args[1].boundary)
            return original[name](*args, **kwargs)
        return wrapped

    for name in names:
        setattr(q, name, wrapper(name))
    try:
        tree = model.forward(parameters, observed, mean)
        objective = evaluate(tree, labels, targets)
        gradient, input_gradient, diagnostics = gradients(tree, objective)
    finally:
        for name, function in original.items():
            setattr(q, name, function)
    expected = {"initial_state": 1, "step": 96, "pullback": 6, "initial_pullback": 1,
                "tick_examples": len(observed)*96}
    if counts != expected:
        raise AssertionError({"physical_call_counts": counts, "expected": expected})
    if not np.array_equal(gradient["body"][68:76], gradient["adapter"][:, 5]):
        raise AssertionError("base/adapter bias VJPs lost their gauge relation")
    return tree, objective, gradient, input_gradient, diagnostics, counts


def direction_checks(parameters, gradient, input_gradient, observed, labels, targets, mean):
    rng = np.random.default_rng(202612259)
    directions = []
    for name, value in parameters.items():
        direction = zero_direction(parameters)
        direction[name] = rng.normal(size=value.shape)
        directions.append((name, normalize(direction)))
    for name in ("token_head", "image_head", "body_initial", "body_phase", "adapter_bias",
                 "actor_readout", "actor_held", "driver_A", "driver_B"):
        direction = zero_direction(parameters)
        if name in ("token_head", "image_head"):
            columns = slice(0, 10) if name == "token_head" else slice(10, 42)
            direction["head_w"][:, columns] = rng.normal(size=direction["head_w"][:, columns].shape)
            direction["head_b"][columns] = rng.normal(size=direction["head_b"][columns].shape)
        elif name.startswith("body_"):
            columns = slice(68, 76) if name == "body_initial" else slice(0, 68)
            direction["body"][columns] = rng.normal(size=direction["body"][columns].shape)
        elif name == "adapter_bias":
            direction["adapter"][:, 5] = rng.normal(size=8)
        elif name.startswith("actor_"):
            rows = slice(0, 8) if name == "actor_readout" else slice(8, 13)
            direction["actor_w"][rows] = rng.normal(size=direction["actor_w"][rows].shape)
        else:
            direction["driver_raw"][0 if name == "driver_A" else 1] = rng.normal(size=5)
        directions.append((name, normalize(direction)))
    for index in range(6):
        directions.append((f"joint_{index}", normalize({name: rng.normal(size=value.shape)
                                                       for name, value in parameters.items()})))
    gauge = zero_direction(parameters)
    gauge["body"][68:76] = rng.normal(size=8)
    gauge["adapter"][:, 5] = -gauge["body"][68:76]
    directions.append(("initial_bias_gauge", normalize(gauge)))
    checks = [record for name, direction in directions for record in
              directional(parameters, direction, gradient, observed, labels, targets, mean, name)]
    for index in range(2):
        direction = np.zeros_like(observed)
        direction[:, model.VISIBLE] = rng.normal(size=(len(observed), 32))
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(input_gradient*direction))
        for h in STEPS:
            central = (loss(parameters, observed+h*direction, labels, targets, mean)
                       - loss(parameters, observed-h*direction, labels, targets, mean))/(2*h)
            checks.append({"name": f"visible_input_{index}", "step": h, "analytic": analytic,
                           "central": central, "scaled_error": abs(analytic-central)/(1+abs(analytic)+abs(central))})
    maximum = max(row["scaled_error"] for row in checks)
    if maximum > 2e-6:
        raise AssertionError(f"complete controlled adjoint failed: {maximum}")
    gauge_rows = [r for r in checks if r["name"] == "initial_bias_gauge"]
    if any(abs(r["analytic"]) > 1e-13 or abs(r["central"]) > 2e-9 for r in gauge_rows):
        raise AssertionError("initial bias gauge did not cancel")
    return {"comparisons": checks, "count": len(checks), "maximum_scaled_error": maximum}


def reject_future_input(parameters, observed, mean):
    bad = observed.copy()
    bad[0, np.flatnonzero(model.MISSING)[0]] = .2
    original = q.step
    calls = []

    def spy(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    q.step = spy
    try:
        try:
            model.forward(parameters, bad, mean)
        except ValueError:
            pass
        else:
            raise AssertionError("unobserved pixel entered the model")
    finally:
        q.step = original
    if calls:
        raise AssertionError("invalid observation reached a physical step")
    return {"rejected_before_physics": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)
    source_names = ("physics.py", "controlled_qvi.py", "controlled_objective.py",
                    "controlled_adjoint.py", "qualification_support.py", "qualification_negatives.py",
                    "verify_controlled_qvi.py", "PROTOCOL.json", "DESIGN_ZH.md")
    hashes = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
              for name in source_names}
    start = time.perf_counter()
    result = {"schema": "hepta.controlled-qvi.synthetic-qualification.v1",
              "source_sha256": hashes, "qvi_dependency_sha256": QVI_SHA256,
              "teacher_sha256": hashlib.sha256(args.teacher.read_bytes()).hexdigest(),
              "benchmark_rows_read": 0, "continuous_or_global_optimality_claim": False}
    try:
        parameters, observed, labels, targets, mean = fixture(args.teacher)
        np.savez_compressed(args.output/"initial_parameters.npz", **parameters)
        np.savez_compressed(args.output/"synthetic_cohort.npz", observed=observed, labels=labels,
                            targets=targets, observed_mean=mean)
        tree, objective, gradient, input_bar, diagnostics, counts = counted_sweep(
            parameters, observed, labels, targets, mean)
        order = list(tree.nodes)
        np.savez_compressed(args.output/"finite_tree.npz",
                            paths=np.asarray(["root" if not p else "".join("AB"[a-1] for a in p) for p in order]),
                            states=np.stack([tree.nodes[p].state.flat() for p in order]),
                            readout=np.stack([tree.nodes[p].readout for p in order]),
                            outputs=np.stack([tree.nodes[p].outputs for p in order]),
                            policies=np.stack([tree.nodes[p].policy for p in order]),
                            risk_weights=np.stack([objective.weights[p] for p in order]))
        result.update(initial_metrics=objective.metrics, physical_call_counts=counts,
                      static_bypass_candidates=static_bypass_candidates(objective),
                      gradient_diagnostics=diagnostics,
                      independent_primal=replay_and_atoms(tree, objective, targets),
                      directions=direction_checks(parameters, gradient, input_bar,
                                                   observed, labels, targets, mean),
                      omission_controls=omitted_chain_checks(parameters, observed, labels, targets, mean),
                      observation_boundary=reject_future_input(parameters, observed, mean))
        final, descent = synthetic_descent(parameters, observed, labels, targets, mean)
        np.savez_compressed(args.output/"synthetic_final_parameters.npz", **final)
        result["synthetic_descent"] = descent
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", exception_type=type(error).__name__, exception=str(error),
                      traceback=traceback.format_exc(), wall_seconds=time.perf_counter()-start)
        (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        raise
    result["wall_seconds"] = time.perf_counter()-start
    result["artifacts"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in args.output.glob("*.npz")}
    if hashes != {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                  for name in source_names}:
        raise RuntimeError("source changed during scientific qualification")
    (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": result["status"], "direction_comparisons": result["directions"]["count"],
                      "maximum_scaled_error": result["directions"]["maximum_scaled_error"],
                      "physical_call_counts": counts, "wall_seconds": result["wall_seconds"]}, allow_nan=False))


if __name__ == "__main__":
    main()
