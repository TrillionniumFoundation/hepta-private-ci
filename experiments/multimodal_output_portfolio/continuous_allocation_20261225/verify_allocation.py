"""Prespecified synthetic qualification; no benchmark data ingress."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback

import numpy as np

import allocation as a


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def value(parameters, centered, labels, targets, forced=None):
    cache = a.forward(parameters, centered, forced_shares=forced)
    loss = a.model.legacy.joint_loss(cache["outputs"][:, None], labels, targets,
                                      np.array([37.]), 4.)[0]
    return loss, cache


def qualify(body, protocol, output):
    rng = np.random.default_rng(protocol["synthetic_seed"])
    centered = rng.normal(0., .25, (3, 64))
    centered[:, a.model.legacy.MISSING] = 0
    labels = np.array([2, 4, 8])
    targets = rng.uniform(.05, .95, (3, 32))
    parameters = a.model.legacy.initialize("conditioned", 37, body)
    parameters["adapter"] = rng.normal(0., .15, (8, 6))
    parameters["driver_a"] = rng.normal(0., .6, 5)
    parameters["driver_b"] = rng.normal(0., .6, 5)
    parameters["allocation_w"] = rng.normal(0., .7, 15)
    parameters["allocation_b"] = np.array([.13])
    np.savez(output/"synthetic_inputs.npz", centered=centered, labels=labels, targets=targets)
    np.savez(output/"parameters.npz", **parameters)
    loss, gradient, observed_bar, cache, metrics = a.loss_and_grad(parameters, centered, labels, targets)
    np.savez(output/"gradient.npz", **gradient, centered_observation=observed_bar)
    np.savez(output/"forward.npz", outputs=cache["outputs"], encoded=cache["encoded"],
             shares=np.stack([n["share"] for n in cache["nodes"]]),
             initial=cache["initial"].flat(),
             intermediate=cache["nodes"][0]["trace"].state(16).flat(),
             final=cache["nodes"][-1]["trace"].state(16).flat())
    checks = []
    for name in list(parameters)+["centered_observation"]:
        direction = rng.normal(size=centered.shape if name == "centered_observation" else parameters[name].shape)
        if name == "centered_observation":
            direction[:, a.model.legacy.MISSING] = 0
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(direction*(observed_bar if name == "centered_observation" else gradient[name])))
        for h in protocol["difference_steps"]:
            results = []
            for sign in (-1, 1):
                candidate = {k: v.copy() for k, v in parameters.items()}
                observed = centered.copy()
                if name == "centered_observation":
                    observed += sign*h*direction
                else:
                    candidate[name] += sign*h*direction
                results.append(value(candidate, observed, labels, targets)[0])
            numeric = (results[1]-results[0])/(2*h)
            checks.append({"group": name, "h": h, "analytic": analytic, "numeric": numeric,
                           "scaled_error": abs(analytic-numeric)/max(1., abs(analytic), abs(numeric))})
    (output/"directions.json").write_text(json.dumps(checks, indent=2)+"\n")
    assert max(c["scaled_error"] for c in checks) < protocol["scaled_tolerance"]
    _, output_bar, _ = a.model.legacy.joint_loss(cache["outputs"][:, None], labels, targets, np.array([37.]), 4.)
    wrong, _ = a.gradients(parameters, centered, cache, output_bar[:, 0], omit_feedback_state=True)
    omissions = {k: float(np.max(np.abs(gradient[k]-wrong[k]))) for k in gradient}
    np.savez(output/"omitted_feedback_gradient.npz", **wrong)
    assert max(omissions.values()) > protocol["minimum_negative_control_difference"]
    endpoints, errors = [], []
    for shares in itertools.product((0., 1.), repeat=2):
        forced = np.broadcast_to(np.array(shares)[:, None], (2, 3))
        _, actual = value(parameters, centered, labels, targets, forced)
        held = []
        for share in shares:
            chosen = actual["driver_a"] if share == 1 else actual["driver_b"]
            held.extend([actual["encoded"]+chosen]*16)
        trace = a.q.rollout(parameters["body"], np.stack(held), 32, state=actual["initial"])
        feature = 2*(trace.state(32).boundary-a.q.LOW)/a.q.SPAN-1
        reference = feature @ parameters["head_w"]+parameters["head_b"]
        errors.append(float(np.max(np.abs(reference-actual["outputs"]))))
        endpoints.append(actual["outputs"])
    assert max(errors) < protocol["endpoint_tolerance"]
    identical = {k: v.copy() for k, v in parameters.items()}
    identical["driver_b"] = identical["driver_a"].copy()
    iloss, igradient, _, icache, _ = a.loss_and_grad(identical, centered, labels, targets)
    endpoint_equal = value(identical, centered, labels, targets, np.zeros((2, 3)))[1]
    assert np.array_equal(icache["outputs"], endpoint_equal["outputs"])
    assert np.all(igradient["allocation_w"] == 0) and np.all(igradient["allocation_b"] == 0)
    mixed_loss, mixed = value(parameters, centered, labels, targets, np.full((2, 3), .5))
    endpoints = np.stack(endpoints, axis=1)
    lottery_loss = a.model.legacy.joint_loss(endpoints, labels, targets, np.full(4, 37.), 4.)[0]
    mixed_p, mixed_i = a.model.legacy.probabilities(mixed["outputs"])
    endpoint_p, endpoint_i = a.model.legacy.probabilities(endpoints)
    np.savez(output/"physical_mixture_and_lottery.npz", physical_outputs=mixed["outputs"],
             endpoint_outputs=endpoints, physical_probabilities=mixed_p,
             lottery_token_probabilities=endpoint_p.mean(1),
             physical_image=mixed_i, endpoint_images=endpoint_i)
    invalid = []
    hidden = centered.copy(); hidden[:, a.model.legacy.MISSING] = .1
    cases = [("missing_pixels", lambda: a.forward(parameters, hidden)),
             ("share_outside_simplex", lambda: a.forward(parameters, centered, forced_shares=np.full((2, 3), 1.1))),
             ("nonfinite_share", lambda: a.forward(parameters, centered, forced_shares=np.full((2, 3), np.nan)))]
    for name, call in cases:
        try:
            call()
        except ValueError:
            invalid.append(name)
        else:
            raise AssertionError("accepted invalid input " + name)
    return {"schema": "hepta.continuous-allocation.qualification.v1", "status": "passed",
            "synthetic_rows": 3, "benchmark_rows_read": 0, "directions": checks,
            "maximum_scaled_error": max(c["scaled_error"] for c in checks),
            "omitted_feedback_maximum_differences": omissions, "endpoint_errors": errors,
            "identical_actuator_allocation_gradient_exact_zero": True,
            "identical_actuator_outputs_exact": True, "invalid_inputs_rejected": invalid,
            "root_ce_feedback": -loss, "root_ce_physical_half_shares": -mixed_loss,
            "root_ce_random_endpoint_lottery": -lottery_loss,
            "physical_vs_lottery_maximum_token_probability_difference": float(np.max(np.abs(mixed_p-endpoint_p.mean(1)))),
            "physical_vs_mean_endpoint_image_difference": float(np.max(np.abs(mixed_i-endpoint_i.mean(1)))),
            "constant_work": 37, "actual_ticks_per_observation": 32, "actual_feedback_calls_per_observation": 2,
            "maximum_mass_error": max(s.state.validate() for n in cache["nodes"] for s in n["trace"].steps),
            "parameter_count": sum(v.size for v in parameters.values()), "metrics": metrics,
            "optimization_updates": 0, "performance_claim": False, "global_optimality_claim": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root/"QUALIFICATION_PROTOCOL.json").read_text())
    if digest(args.teacher) != protocol["teacher_sha256"]:
        raise ValueError("wrong teacher fixture")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        body = np.frombuffer(args.teacher.read_bytes(), dtype="<f8", count=76, offset=198).copy()
        report = qualify(body, protocol, args.output)
    except Exception as error:
        report = {"schema": "hepta.continuous-allocation.qualification.v1", "status": "failed",
                  "error": repr(error), "traceback": traceback.format_exc(),
                  "wall_seconds": time.perf_counter()-started}
        (args.output/"qualification.json").write_text(json.dumps(report, indent=2)+"\n")
        raise
    report["wall_seconds"] = time.perf_counter()-started
    report["source_sha256"] = {p.name: digest(p) for p in sorted(root.iterdir()) if p.suffix in (".py", ".json", ".md")}
    report["artifact_sha256"] = {p.name: digest(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    (args.output/"qualification.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("directions", "source_sha256", "artifact_sha256")}, indent=2))


if __name__ == "__main__":
    main()
