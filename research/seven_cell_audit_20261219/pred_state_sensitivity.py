"""Read-only finite-horizon GRU diagnostic on one fixed development image.

No fitting, model editing, label decoding, confirmation data, or quality gate.
The temporal state Jacobian is not the network input-output Jacobian and its
six-step log gain is not an asymptotic Lyapunov exponent.
"""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time

import numpy as np


MODEL_SHA = "a6a13b6532a22be0c410cb2728a02be832037912424687811639f764006e925e"
FIT_SHA = "03912c2504238070eb1c85c318b82670105d674e3c95ddfe451d9000ae935d93"
PANEL_SHA = "6fb9a71db2836089b38c6511a16fa50320af70aeb5b306101db2997f2752f75c"
EPSILONS = (1e-4, 1e-5, 1e-6)
ARMS = ("frozen", "sequential", "joint", "enumeration")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def state_jacobian(model, x, h):
    """J[out, in], with observations fixed and column-vector perturbations."""
    p = model.params
    z = np.exp(-np.logaddexp(0.0, -(x @ p["Wz"] + h @ p["Uz"] + p["bz"])))
    r = np.exp(-np.logaddexp(0.0, -(x @ p["Wr"] + h @ p["Ur"] + p["br"])))
    n = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"])
    dz = np.diag(z * (1 - z)) @ p["Uz"].T
    dr = np.diag(r * (1 - r)) @ p["Ur"].T
    dn = np.diag(1 - n * n) @ p["Un"].T @ (np.diag(r) + np.diag(h) @ dr)
    return np.diag(1 - z) + np.diag(n - h) @ dz + np.diag(z) @ dn


def advance(model, x, h):
    return model.observe(x[None, :], {"fast": h[None, :]})["fast"][0]


def rollout(model, episode, h):
    for x in episode:
        h = advance(model, x, h)
    return h


def central_difference(function, state, epsilon):
    basis = np.eye(len(state)) * epsilon
    return np.column_stack(
        [(function(state + d) - function(state - d)) / (2 * epsilon) for d in basis]
    )


def stats(values):
    a = np.asarray(values, dtype=float)
    require(a.size > 0 and np.isfinite(a).all(), "nonfinite diagnostic")
    return dict(min=float(a.min()), mean=float(a.mean()), max=float(a.max()))


def spectrum(matrix):
    s = np.linalg.svd(matrix, compute_uv=False)
    require(np.isfinite(s).all(), "nonfinite singular spectrum")
    tolerance = np.finfo(float).eps * max(matrix.shape) * s[0]
    rank = int((s > tolerance).sum())
    if s[0] == 0:
        entropy_rank = 0.0
    else:
        energy = (s / s[0]) ** 2
        probabilities = energy[energy > 0] / energy.sum()
        entropy_rank = float(np.exp(-np.sum(probabilities * np.log(probabilities))))
    return dict(
        singular_values=s.tolist(),
        numerical_rank=rank,
        rank_tolerance=float(tolerance),
        energy_entropy_rank=entropy_rank,
        condition_number=float(s[0] / s[-1]) if rank == len(s) else None,
    )


def counterexamples():
    first, second = np.diag([1.0, 0.0]), np.diag([0.0, 1.0])
    nonnormal = np.array([[0.5, 5.0], [0.0, 0.5]])
    require(np.linalg.norm(first, 2) == np.linalg.norm(second, 2) == 1.0, "projector")
    require(np.linalg.norm(second @ first, 2) == 0.0, "product")
    require(np.linalg.norm(nonnormal, 2) > 5.0, "transient amplification")
    return dict(
        unit_norm_rank_one=spectrum(first),
        unit_norm_projector_product=spectrum(second @ first),
        stable_eigenvalues_transient_gain=dict(
            eigenvalues=np.linalg.eigvals(nonnormal).tolist(), **spectrum(nonnormal)
        ),
    )


def analyze(model, episodes):
    local_maxima, local_minima, final_spectra, finite_gains, upper_bounds = (
        [],
        [],
        [],
        [],
        [],
    )
    error = {str(epsilon): dict(local=0.0, product=0.0) for epsilon in EPSILONS}
    checks = 0
    for episode_index, episode in enumerate(episodes):
        state, product = np.zeros(model.h), np.eye(model.h)
        top, bottom = [], []
        for x in episode:
            jacobian = state_jacobian(model, x, state)
            singular = np.linalg.svd(jacobian, compute_uv=False)
            top.append(float(singular[0]))
            bottom.append(float(singular[-1]))
            if episode_index < 2:
                for epsilon in EPSILONS:
                    numerical = central_difference(
                        lambda h: advance(model, x, h), state, epsilon
                    )
                    delta = float(np.max(np.abs(numerical - jacobian)))
                    error[str(epsilon)]["local"] = max(
                        error[str(epsilon)]["local"], delta
                    )
                    checks += 1
            product = jacobian @ product
            state = advance(model, x, state)
        if episode_index < 2:
            for epsilon in EPSILONS:
                numerical = central_difference(
                    lambda h: rollout(model, episode, h), np.zeros(model.h), epsilon
                )
                delta = float(np.max(np.abs(numerical - product)))
                error[str(epsilon)]["product"] = max(
                    error[str(epsilon)]["product"], delta
                )
                checks += 1
        result = spectrum(product)
        maximum = result["singular_values"][0]
        bound = float(np.prod(top))
        require(maximum <= bound + 1e-12 * max(1.0, bound), "product norm bound")
        final_spectra.append(result)
        finite_gains.append(math.log(maximum) / len(episode) if maximum > 0 else None)
        upper_bounds.append(bound)
        local_maxima.append(top)
        local_minima.append(bottom)
    require(
        max(value for row in error.values() for value in row.values()) < 1e-7,
        "analytic Jacobian disagrees with actual observe/rollout finite differences",
    )
    return dict(
        transitions=int(np.prod(episodes.shape[:2])),
        local_sigma_max=local_maxima,
        local_sigma_min=local_minima,
        local_sigma_max_summary=stats(local_maxima),
        local_sigma_min_summary=stats(local_minima),
        finite_horizon_spectra=final_spectra,
        finite_horizon_log_gain_per_step=finite_gains,
        finite_horizon_sigma_max_summary=stats(
            [r["singular_values"][0] for r in final_spectra]
        ),
        finite_horizon_sigma_min_summary=stats(
            [r["singular_values"][-1] for r in final_spectra]
        ),
        finite_horizon_energy_entropy_rank_summary=stats(
            [r["energy_entropy_rank"] for r in final_spectra]
        ),
        product_of_local_norms=upper_bounds,
        finite_difference_error=error,
        finite_difference_matrix_checks=checks,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--model-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    require(not args.output.exists(), "output must be absent")
    require(args.case.name == "2026121931-1", "only the frozen development case")
    require(sha(args.model_source) == MODEL_SHA, "model implementation changed")
    manifest_path = args.case / "FIT_EVIDENCE.json"
    require(sha(manifest_path) == FIT_SHA, "development fit evidence changed")
    evidence = json.loads(manifest_path.read_text())
    records = {row["path"]: row for row in evidence["files"]}
    require(len(records) == len(evidence["files"]), "duplicate evidence paths")
    names = ["warmup-model/prewarmup-pred.npz"] + [
        f"models/{arm}-phase-{phase}-pred.npz" for arm in ARMS for phase in range(1, 5)
    ]
    panel = "fit-panels/warmup.npz"
    inputs = [*names, panel]
    before = {name: sha(args.case / name) for name in inputs}
    for name in inputs:
        require(
            before[name] == records[name]["sha256"]
            and (args.case / name).stat().st_size == records[name]["bytes"],
            "original input no longer matches fit evidence: " + name,
        )
    require(before[panel] == PANEL_SHA, "fixed warmup observations changed")
    # np.load is lazy: decode only the pre-existing observation array.
    with np.load(args.case / panel, allow_pickle=False) as data:
        episodes = data["episodes"].copy()
    require(episodes.shape == (64, 6, 5) and np.isfinite(episodes).all(), "panel shape")
    spec = importlib.util.spec_from_file_location(
        "frozen_pred_model", args.model_source
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    results = []
    for name in names:
        model = module.Model.load(args.case / name)
        require(
            model.kind == "gru" and model.h == 6 and model.d == 5, "fixed GRU shape"
        )
        result = analyze(model, episodes)
        result.update(
            kind="checkpoint",
            path=name,
            sha256=before[name],
            config=model.config,
            optimizer_steps=model.steps,
        )
        results.append(result)
    require(
        {name: sha(args.case / name) for name in inputs} == before
        and sha(manifest_path) == FIT_SHA
        and sha(args.model_source) == MODEL_SHA,
        "read-only inputs changed",
    )
    summary = dict(
        kind="summary",
        schema="hepta.pred-state-sensitivity.v1",
        status="VERIFIED_READ_ONLY_DEVELOPMENT",
        script_sha256=sha(Path(__file__)),
        model_source_sha256=MODEL_SHA,
        fit_evidence_sha256=FIT_SHA,
        panel_sha256=PANEL_SHA,
        decoded_panel_arrays=["episodes"],
        checkpoints=len(results),
        transitions=sum(row["transitions"] for row in results),
        finite_difference_matrix_checks=sum(
            row["finite_difference_matrix_checks"] for row in results
        ),
        finite_difference_epsilons=list(EPSILONS),
        counterexamples=counterexamples(),
        input_sha256_unchanged=True,
        training_performed=False,
        confirmation_data_read=False,
        labels_decoded=False,
        inferential_claims=False,
        python=platform.python_version(),
        numpy=np.__version__,
        wall_seconds=time.perf_counter() - started_wall,
        process_cpu_seconds=time.process_time() - started_cpu,
    )
    with args.output.open("x") as stream:
        for row in [summary, *results]:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(summary, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
