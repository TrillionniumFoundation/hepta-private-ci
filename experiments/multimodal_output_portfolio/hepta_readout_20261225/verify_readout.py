"""Synthetic qualification of explicit readout, true VJP and weight transfer."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import readout_model as model


TEACHER_SHA = "5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de"


def norm_error(a, b):
    return abs(a-b)/max(1., abs(a), abs(b))


def qualify(body, output):
    rng = np.random.default_rng(2026122511)
    centered = rng.normal(0., .2, (3, 64))
    centered[:, model.legacy.MISSING] = 0
    labels = np.array([0, 4, 9])
    targets = rng.uniform(.05, .95, (3, 32))
    direct = model.legacy.initialize("direct", 17, body)
    mapped = model.transfer_direct(direct, body)
    original = model.legacy.forward(direct, centered, "direct")
    actual = model.forward(mapped, centered, depths=(0,))
    incorrectly_reused = model.forward(mapped, centered, depths=(0,), profile="upper_mean_last8")
    mapping_errors = {k: float(np.max(np.abs(original[k]-actual[k])))
                      for k in ("encoded", "features", "outputs")}
    old_error = float(np.max(np.abs(original["outputs"]-incorrectly_reused["outputs"])))
    assert max(mapping_errors.values()) < 2e-12
    assert old_error > 1e-3, "legacy profile must not masquerade as the new map"
    p0, i0 = model.legacy.probabilities(original["outputs"])
    p1, i1 = model.legacy.probabilities(actual["outputs"])
    assert np.max(np.abs(p0-p1)) < 2e-12
    assert np.array_equal(np.rint(i0*255).astype(np.uint8), np.rint(i1*255).astype(np.uint8))
    w = np.array([[1, 0, 0, 0, 0, 1, 0, 0], [0, 1, 0, 0, 0, 0, 1, 0],
                  [0, 0, 1, 0, 0, 0, 0, 1], [0, 0, 0, 1, 0, 1, 1, 0],
                  [0, 0, 0, 0, 1, 0, 1, 1]], dtype=np.float64)/3
    rank_direct = {k: v.copy() for k, v in direct.items()}
    rank_direct["hidden_w"], rank_direct["hidden_b"] = w, np.zeros(8)
    rank_mapped = model.transfer_direct(rank_direct, body)
    raw = body[68:76]+rank_mapped["adapter"][:, 5]
    full_jacobian = 2*model.q.sigmoid_derivative(raw)[:, None]*rank_mapped["adapter"][:, :5]
    legacy_jacobian = np.concatenate((full_jacobian[4:], full_jacobian[4:]), axis=0)
    full_s = np.linalg.svd(full_jacobian, compute_uv=False)
    old_s = np.linalg.svd(legacy_jacobian, compute_uv=False)
    null_direction = np.linalg.svd(full_jacobian[4:], full_matrices=True)[2][-1]
    assert np.linalg.matrix_rank(full_jacobian, tol=1e-10) == 5
    assert np.linalg.matrix_rank(legacy_jacobian, tol=1e-10) == 4
    assert np.linalg.norm(legacy_jacobian @ null_direction) < 1e-12
    assert np.linalg.norm(full_jacobian @ null_direction) > .01
    parameters = {k: v.copy() for k, v in mapped.items()}
    parameters["adapter"] += rng.normal(0., .03, parameters["adapter"].shape)
    checks = []
    for profile in model.PROFILES:
        for depths in ((0,), model.legacy.DEPTHS):
            loss, gradient, input_bar, _ = model.loss_and_grad(
                parameters, centered, labels, targets, profile=profile, depths=depths)
            for group in list(parameters)+["centered_observation"]:
                direction = rng.normal(size=centered.shape if group == "centered_observation" else parameters[group].shape)
                if group == "centered_observation":
                    direction[:, model.legacy.MISSING] = 0
                direction /= np.linalg.norm(direction)
                analytical = float(np.sum(direction*(input_bar if group == "centered_observation" else gradient[group])))
                for h in (2e-5, 1e-5):
                    values = []
                    for sign in (-1, 1):
                        candidate = {k: v.copy() for k, v in parameters.items()}
                        observed = centered.copy()
                        if group == "centered_observation":
                            observed += sign*h*direction
                        else:
                            candidate[group] += sign*h*direction
                        cache = model.forward(candidate, observed, profile=profile, depths=depths)
                        value = model.legacy.joint_loss(cache["outputs"], labels, targets,
                                                       np.array([3.+d for d in depths]), 4.)[0]
                        values.append(value)
                    numerical = (values[1]-values[0])/(2*h)
                    error = norm_error(analytical, numerical)
                    checks.append({"profile": profile, "depths": list(depths), "group": group,
                                   "h": h, "analytical": analytical, "numerical": numerical,
                                   "scaled_error": error})
                    assert error < 2e-8, checks[-1]
    invalid = []
    too_wide = {k: v.copy() for k, v in direct.items()}
    too_wide["hidden_w"][0, 0] = 9.
    bad_observed = centered.copy()
    bad_observed[:, np.flatnonzero(model.legacy.MISSING)[0]] = .1
    cases = [("transformed_box_exceeded", lambda: model.transfer_direct(too_wide, body)),
             ("unrecognized_readout", lambda: model.forward(mapped, centered, profile="legacy_alias")),
             ("hidden_target_pixel", lambda: model.forward(mapped, bad_observed)),
             ("duplicate_exit", lambda: model.forward(mapped, centered, depths=(0, 0)))]
    for name, call in cases:
        try:
            call()
        except ValueError:
            invalid.append(name)
        else:
            raise AssertionError("invalid input accepted: " + name)
    np.savez(output/"synthetic_vectors.npz", centered=centered, targets=targets, labels=labels,
             direct_outputs=original["outputs"], mapped_outputs=actual["outputs"],
             legacy_reused_outputs=incorrectly_reused["outputs"],
             initial_state=actual["trace"].initial.flat(), full_jacobian=full_jacobian,
             legacy_jacobian=legacy_jacobian, null_direction=null_direction)
    np.savez(output/"synthetic_direct.npz", **direct)
    np.savez(output/"synthetic_mapped.npz", **mapped)
    return {"schema": "hepta.hcsn.readout.qualification.v1", "profile": model.PROFILE_ID,
            "synthetic_rows": len(centered), "benchmark_rows_read": 0,
            "mapping_maximum_errors": mapping_errors, "legacy_reuse_logit_error": old_error,
            "exact_missing_u8": True, "initial_mass_error": actual["trace"].initial.validate(),
            "rank_example": {"full_singular_values": full_s.tolist(), "legacy_singular_values": old_s.tolist(),
                             "full_rank": 5, "legacy_rank": 4,
                             "full_null_direction_response": float(np.linalg.norm(full_jacobian@null_direction))},
            "directional_checks": checks, "maximum_scaled_error": max(x["scaled_error"] for x in checks),
            "rejected_invalid_cases": invalid, "tolerance": 2e-8,
            "scope": "finite synthetic qualification; real-arithmetic equivalence is proved separately"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("retain original results: output must be new")
    raw = args.teacher.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TEACHER_SHA:
        raise ValueError("wrong retained teacher")
    args.output.mkdir(parents=True)
    started = time.monotonic()
    result = qualify(np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy(), args.output)
    result["wall_seconds"] = time.monotonic()-started
    result["teacher_sha256"] = TEACHER_SHA
    root = Path(__file__).resolve().parent
    result["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (root/"readout_model.py", root/"verify_readout.py", root/"PROTOCOL.json")}
    result["dependency_sha256"] = model.DEPENDENCIES
    result["artifacts"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(args.output.glob("*.npz"))}
    (args.output/"qualification.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("directional_checks", "source_sha256", "dependency_sha256", "artifacts")}, indent=2))


if __name__ == "__main__":
    main()
