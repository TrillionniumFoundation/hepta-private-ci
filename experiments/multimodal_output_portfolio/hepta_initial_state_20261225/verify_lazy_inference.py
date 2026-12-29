"""Check real lazy execution against separately evaluated static trajectories."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import infer_qvi_policy as infer
import joint_model as model
from moment_profile import MomentProfile
from visible_moment_critic import VisibleMomentCritic


def fixed_critics(exit_depth, mixed=False):
    critics = []
    for depth in model.DEPTHS:
        names = ("Emit",) if depth == 64 else ("Emit", "Continue")
        coefficients = np.zeros((416, len(names)))
        coefficients[0, 0] = .2 if depth >= exit_depth else .8
        if len(names) == 2:
            coefficients[0, 1] = .8 if depth >= exit_depth else .2
        if mixed and depth == 0:
            coefficients[0] = .4
            coefficients[409, 0] = .05
            coefficients[409, 1] = -.05
        critics.append(VisibleMomentCritic(MomentProfile(4., -.0355, 1.), 64, 71, names,
            np.zeros(415), np.ones(415), coefficients, f"synthetic-fixed-exit-{exit_depth}-{depth}"))
    return critics


def verify(teacher):
    rng = np.random.default_rng(202612256)
    observed = np.where(model.VISIBLE, rng.uniform(size=(7, 64)), 0.)
    mean = observed.mean(0)
    parameters = model.initialize("conditioned", 71, teacher)
    parameters["adapter"][:] = rng.normal(0, .1, (8, 6))
    immutable_before = {k: v.tobytes() for k, v in parameters.items()}
    cache = model.forward(parameters, observed-mean, "conditioned")
    results = []
    original_step = model.q.step
    observed_ticks = []

    def counted_step(p, state, inputs):
        observed_ticks.append(len(inputs))
        return original_step(p, state, inputs)

    try:
        model.q.step = counted_step
        for j, depth in enumerate(model.DEPTHS):
            observed_ticks.clear()
            result = infer.infer_dynamic(parameters, mean, observed, fixed_critics(depth))
            independent_tick_count = sum(observed_ticks)
            error = float(np.max(np.abs(result["outputs"]-cache["outputs"][:, j])))
            if (error > 2e-11 or independent_tick_count != 7*depth
                    or np.any(result["controller_calls"] != j+1)
                    or np.any(result["charged_work"] != 3+depth+j+1)):
                raise AssertionError("fixed-exit lazy execution differs from its actual path")
            results.append({"forced_exit": depth, "maximum_output_error": error,
                            "independently_counted_tick_examples": independent_tick_count,
                            "actual_step_invocations": len(observed_ticks)})
        observed_ticks.clear()
        mixed = infer.infer_dynamic(parameters, mean, observed, fixed_critics(16, mixed=True))
        expected_exit = np.where(cache["encoded"][:, 0] > 0, 16, 0)
        if not np.any(expected_exit == 0) or not np.any(expected_exit == 16):
            raise AssertionError("qualification did not exercise a split cohort")
        expected_outputs = np.stack([cache["outputs"][i, 1 if d else 0] for i, d in enumerate(expected_exit)])
        error = float(np.max(np.abs(mixed["outputs"]-expected_outputs)))
        if (not np.array_equal(mixed["exit_depth"], expected_exit) or error > 2e-11
                or sum(observed_ticks) != int(expected_exit.sum())):
            raise AssertionError("mixed policy advanced an unchosen cohort or changed its output")
        results.append({"mixed_exit_counts": {str(d): int(np.sum(expected_exit == d)) for d in (0, 16)},
                        "maximum_output_error": error,
                        "independently_counted_tick_examples": sum(observed_ticks),
                        "actual_step_invocations": len(observed_ticks)})
        bad = observed.copy()
        bad[0, np.flatnonzero(model.MISSING)[0]] = .25
        observed_ticks.clear()
        try:
            infer.infer_dynamic(parameters, mean, bad, fixed_critics(16))
        except ValueError:
            pass
        else:
            raise AssertionError("unobserved pixel accepted")
        if observed_ticks:
            raise AssertionError("invalid input mutated a future trajectory")
    finally:
        model.q.step = original_step
    if any(parameters[k].tobytes() != v for k, v in immutable_before.items()):
        raise AssertionError("inference mutated model parameters")
    return {"checks": results, "unobserved_pixels_rejected_before_step": True,
            "parameters_unchanged": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    raw = args.teacher.read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid teacher")
    result = verify(np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy())
    result["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [Path(__file__), Path(infer.__file__), Path(model.__file__), Path(model.q.__file__)]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
