"""Synthetic composition gate before real model fitting; no benchmark labels."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import joint_model as model


def verify(teacher_body):
    rng = np.random.default_rng(202612255)
    images = rng.uniform(0, 1, (3, 64))
    observed = np.where(model.VISIBLE, images, 0.)
    centered = observed-observed.mean(0)
    labels = np.array([2, 3, 7])
    comparisons = []
    direct_moment_errors = []
    for arm in ("fixed", "conditioned", "direct"):
        parameters = model.initialize(arm, 17, teacher_body)
        if arm == "conditioned":
            parameters["adapter"][:] = rng.normal(0, .1, (8, 6))
        for eta in (0., 4.):
            loss, gradients, _ = model.train_step(parameters, centered, labels, images[:, model.MISSING], arm, eta)
            for name, values in parameters.items():
                direction = rng.normal(size=values.shape)
                direction /= np.linalg.norm(direction)
                expected = float(np.sum(gradients[name]*direction))
                for h in (2e-5, 1e-5):
                    objectives = []
                    for sign in (-1, 1):
                        candidate = dict(parameters)
                        candidate[name] = values+sign*h*direction
                        cache = model.forward(candidate, centered, arm)
                        value, _, _ = model.joint_loss(cache["outputs"], labels, images[:, model.MISSING],
                                                        model.static_work(arm), eta)
                        objectives.append(value)
                    actual = (objectives[1]-objectives[0])/(2*h)
                    scaled = abs(expected-actual)/(1+abs(expected)+abs(actual))
                    comparisons.append({"arm": arm, "eta": eta, "group": name, "h": h,
                                        "analytic": expected, "central": actual, "scaled_error": scaled})
            if eta:
                cache = model.forward(parameters, centered, arm)
                law = model.exact_output_law(cache["outputs"], labels, images, observed,
                                             model.static_work(arm), eta, quantize=False)
                brute_loss = np.log(np.mean(law["exp_moment"]))/eta
                direct_moment_errors.append(abs(loss-float(brute_loss)))
    maximum = max(x["scaled_error"] for x in comparisons)
    if maximum > 2e-6 or max(direct_moment_errors) > 2e-14:
        raise AssertionError({"gradient": maximum, "joint_moment": direct_moment_errors})
    return {"comparisons": comparisons, "count": len(comparisons), "maximum_scaled_error": maximum,
            "exact_ten_atom_moment_errors": direct_moment_errors}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    start = time.perf_counter()
    raw = args.teacher.read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid retained teacher")
    result = verify(np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy())
    result["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [Path(__file__), Path(model.__file__), Path(model.q.__file__)]}
    result["wall_seconds"] = time.perf_counter()-start
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"count": result["count"], "maximum_scaled_error": result["maximum_scaled_error"],
                      "exact_ten_atom_moment_errors": result["exact_ten_atom_moment_errors"],
                      "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
