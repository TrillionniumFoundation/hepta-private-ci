"""Fixed derivative/algebra checks; never calls the training routine."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

sys.dont_write_bytecode = True

TOLERANCES = {
    "direction_step": 1e-5,
    "jvp_relative": 1e-7,
    "adjoint_relative": 1e-10,
    "gradient_relative": 1e-9,
    "regularizer_hvp_relative": 1e-9,
    "ggn_hvp_relative": 1e-9,
    "ggn_symmetry_relative": 1e-10,
    "ggn_psd_scaled_negative": 1e-10,
    "penalty_relative": 1e-10,
    "psd_projection_scaled_negative": 1e-10,
    "epsilon_jvp_relative": 1e-8,
    "canonical_metric_relative": 1e-9,
    "canonical_penalty_relative": 1e-9,
    "relative_norm_floor": 1e-12,
}


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def relative(actual, expected):
    return float((actual - expected).norm()) / max(
        float(expected.norm()), TOLERANCES["relative_norm_floor"]
    )


def check_fixture(label, original, anchors, keys, text, targets, generator):
    geometry = solver.Geometry(original, anchors)
    width = original.shape[0]
    perturb = (
        solver.sym(torch.randn(width, width, generator=generator, dtype=torch.float64))
        / width
    )
    transport = geometry.eye + 0.02 * perturb
    direction = solver.sym(
        torch.randn(width, width, generator=generator, dtype=torch.float64)
    )
    direction /= direction.norm()
    other = solver.sym(
        torch.randn(width, width, generator=generator, dtype=torch.float64)
    )
    other /= other.norm()
    objective = solver.Objective(geometry, keys, text, targets)
    context = objective.context(transport)
    output = {
        "name": label,
        "shape": list(original.shape),
        "rows": len(keys),
        "checks": {},
        "geometry": geometry.summary,
    }

    def gate(name, value, limit):
        output["checks"][name] = {
            "value": value,
            "limit": limit,
            "passed": bool(value <= limit),
        }

    def original_penalty(t):
        w = (
            geometry.w0
            + geometry.sinvhalf @ (solver.sym(t) - geometry.eye) @ geometry.b
        )
        delta = w - geometry.w0
        return (delta.square().sum() + 1024 * (anchors @ delta).square().sum()) / (
            len(keys) * w.shape[1]
        )

    def original_scores(t):
        return core.projected(keys, text, geometry.weight(t))

    def original_loss(t):
        return F.cross_entropy(original_scores(t), targets) + original_penalty(t)

    step = TOLERANCES["direction_step"]
    actual_jvp = objective.score_jvp(context, direction)
    finite = (
        original_scores(transport + step * direction)
        - original_scores(transport - step * direction)
    ) / (2 * step)
    gate(
        "jvp_central_difference",
        relative(actual_jvp, finite),
        TOLERANCES["jvp_relative"],
    )
    cotangent = torch.randn(
        context["scores"].shape, generator=generator, dtype=torch.float64
    )
    lhs = float(solver.inner(actual_jvp, cotangent))
    rhs = float(solver.inner(direction, objective.score_vjp(context, cotangent)))
    gate(
        "jvp_vjp_adjoint",
        abs(lhs - rhs) / max(1.0, abs(lhs), abs(rhs)),
        TOLERANCES["adjoint_relative"],
    )
    variable = transport.detach().clone().requires_grad_(True)
    expected_gradient = torch.autograd.grad(original_loss(variable), variable)[0]
    gate(
        "original_loss_gradient",
        relative(objective.gradient(context), expected_gradient),
        TOLERANCES["gradient_relative"],
    )
    _, expected_regularizer = torch.autograd.functional.hvp(
        original_penalty, transport, direction
    )
    gate(
        "original_regularizer_hvp",
        relative(geometry.penalty_hvp(direction, len(keys)), expected_regularizer),
        TOLERANCES["regularizer_hvp_relative"],
    )
    _, expected_jvp = torch.autograd.functional.jvp(
        original_scores, transport, direction
    )
    probabilities = original_scores(transport).softmax(dim=1)
    hvalue = (
        probabilities
        * (expected_jvp - (probabilities * expected_jvp).sum(dim=1, keepdim=True))
        / len(keys)
    )
    _, expected_vjp = torch.autograd.functional.vjp(original_scores, transport, hvalue)
    expected_ggn = expected_vjp + expected_regularizer
    actual_ggn = objective.ggn_hvp(context, direction)
    gate(
        "ggn_vs_autograd_jvp_vjp",
        relative(actual_ggn, expected_ggn),
        TOLERANCES["ggn_hvp_relative"],
    )
    h_other = objective.ggn_hvp(context, other)
    lhs, rhs = (
        float(solver.inner(other, actual_ggn)),
        float(solver.inner(direction, h_other)),
    )
    gate(
        "ggn_bilinear_symmetry",
        abs(lhs - rhs) / max(1.0, abs(lhs), abs(rhs)),
        TOLERANCES["ggn_symmetry_relative"],
    )
    quadratic = float(solver.inner(direction, actual_ggn))
    gate(
        "ggn_positive_semidefinite",
        max(0.0, -quadratic) / max(1.0, float(direction.square().sum())),
        TOLERANCES["ggn_psd_scaled_negative"],
    )
    e = transport - geometry.eye
    algebraic = (e.T @ geometry.g @ e @ geometry.q0).trace() / (
        len(keys) * original.shape[1]
    )
    gate(
        "original_penalty_vs_true_g_formula",
        relative(algebraic, original_penalty(transport)),
        TOLERANCES["penalty_relative"],
    )
    output["checks"]["identity_weight_exact"] = {
        "passed": bool(torch.equal(geometry.weight(geometry.eye), original))
    }
    output["score_native_max_abs"] = float(
        (context["scores"] - original_scores(transport)).abs().max()
    )
    output["checks"]["score_native_exact"] = {
        "passed": bool(torch.equal(context["scores"], original_scores(transport)))
    }
    output["derivative_checks_only"] = True
    output["optimizer_called"] = False
    return output


def boundary_checks(generator):
    n = 4
    original = torch.eye(n, dtype=torch.float64)
    geometry = solver.Geometry(original, torch.zeros(2, n, dtype=torch.float64))
    keys = solver.EPS * torch.tensor(
        [[0.1, 0, 0, 0], [0, 0.2, 0, 0], [0, 0, 0, 0]], dtype=torch.float64
    )
    text = torch.cat((original, original[:1] * solver.EPS / 10), dim=0)
    objective = solver.Objective(geometry, keys, text, torch.tensor([0, 1, 4]))
    direction = (
        solver.sym(torch.randn(n, n, generator=generator, dtype=torch.float64)) / 10
    )
    context = objective.context(geometry.eye)
    step = TOLERANCES["direction_step"]
    expected = (
        core.projected(keys, text, geometry.weight(geometry.eye + step * direction))
        - core.projected(keys, text, geometry.weight(geometry.eye - step * direction))
    ) / (2 * step)
    error = relative(objective.score_jvp(context, direction), expected)
    kink = solver.Objective(
        geometry, solver.EPS * original[:1], original, torch.tensor([0])
    )
    code = None
    try:
        kink.context(geometry.eye)
    except solver.NumericalStateError as exc:
        code = str(exc)
    matrix = torch.diag(torch.tensor([-0.2, 0.0, 0.3, 1.2], dtype=torch.float64))
    projected, record = solver.project_psd(matrix)
    eigen = torch.linalg.eigvalsh(projected)
    scaled = max(0.0, -float(eigen.min())) / max(1.0, float(eigen.abs().max()))
    return {
        "name": "epsilon_and_psd",
        "checks": {
            "epsilon_active_jvp": {
                "value": error,
                "limit": TOLERANCES["epsilon_jvp_relative"],
                "passed": error <= TOLERANCES["epsilon_jvp_relative"],
            },
            "epsilon_exact_boundary_refused": {
                "code": code,
                "passed": code == "NONDIFFERENTIABLE_NORM",
            },
            "psd_projection": {
                "value": scaled,
                "limit": TOLERANCES["psd_projection_scaled_negative"],
                "passed": scaled <= TOLERANCES["psd_projection_scaled_negative"],
            },
        },
        "projection": record,
    }


def canonical_checks(generator):
    w0 = torch.randn(5, 8, generator=generator, dtype=torch.float64)
    anchors = torch.randn(9, 5, generator=generator, dtype=torch.float64)
    geometry = solver.Geometry(w0, anchors)
    diagonal = torch.diag(torch.tensor([0.5, 0.8, 1.0, 1.2, 1.5], dtype=torch.float64))
    weight = geometry.weight(diagonal)
    rotation, _ = torch.linalg.qr(
        torch.randn(8, 8, generator=generator, dtype=torch.float64)
    )
    rotated = weight @ rotation
    canonical, record = solver.canonical_factor(geometry, rotated)
    metric_error = relative(canonical @ canonical.T, rotated @ rotated.T)
    delta = canonical - w0
    target = float(
        (weight - w0).square().sum() + 1024 * (anchors @ (weight - w0)).square().sum()
    )
    actual = float(delta.square().sum() + 1024 * (anchors @ delta).square().sum())
    error = abs(actual - target) / max(abs(target), 1e-12)
    return {
        "name": "weighted_procrustes",
        "record": record,
        "checks": {
            "same_metric": {
                "value": metric_error,
                "limit": TOLERANCES["canonical_metric_relative"],
                "passed": metric_error <= TOLERANCES["canonical_metric_relative"],
            },
            "same_minimum_penalty_as_transport": {
                "value": error,
                "limit": TOLERANCES["canonical_penalty_relative"],
                "passed": error <= TOLERANCES["canonical_penalty_relative"],
            },
            "penalty_does_not_increase": {
                "passed": actual
                <= record["original_penalty_numerator"]
                + 1e-9 * max(1.0, record["original_penalty_numerator"])
            },
        },
    }


def pcg_state_checks():
    class IdentityPreconditioner:
        @staticmethod
        def precondition(residual, count, damping):
            return residual.clone()

    class LinearFixture:
        count = 1
        geometry = IdentityPreconditioner()

        def __init__(self, scale):
            self.scale = scale

        def ggn_hvp(self, context, direction, damping):
            return self.scale * direction

    gradient = torch.tensor([[2.0, 0.5], [0.5, -1.0]], dtype=torch.float64)
    value, record = solver.pcg(LinearFixture(2), {}, gradient, 0.0)
    zero, zr = solver.pcg(LinearFixture(2), {}, torch.zeros_like(gradient), 0.0)
    observed = {}
    for label, scale, argument in (
        ("negative_curvature", -1, gradient),
        ("nonfinite_rhs", 2, gradient * torch.nan),
    ):
        try:
            solver.pcg(LinearFixture(scale), {}, argument, 0.0)
        except solver.NumericalStateError as error:
            observed[label] = str(error)
    return {
        "name": "pcg_fixed_linear_states",
        "checks": {
            "known_positive_linear_solution": {
                "passed": bool(torch.equal(value, -gradient / 2))
                and record["iterations"] == 1
            },
            "zero_rhs": {
                "passed": bool(torch.equal(zero, torch.zeros_like(gradient)))
                and zr["status"] == "ZERO_RIGHT_HAND_SIDE"
            },
            "negative_curvature_refused": {
                "code": observed.get("negative_curvature"),
                "passed": observed.get("negative_curvature")
                == "PCG_NONPOSITIVE_CURVATURE",
            },
            "nonfinite_rhs_refused": {
                "code": observed.get("nonfinite_rhs"),
                "passed": observed.get("nonfinite_rhs")
                == "PCG_NONFINITE_RIGHT_HAND_SIDE",
            },
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    if sha(args.protocol) != args.protocol_sha256:
        raise ValueError("external numerical protocol pin")
    protocol = json.loads(args.protocol.read_text())
    if (
        protocol["tolerances"] != TOLERANCES
        or sha(__file__) != protocol["gate_runner_sha256"]
    ):
        raise ValueError("frozen gate source or tolerances")
    solver_path = Path(__file__).with_name("transport_solver.py")
    if sha(solver_path) != protocol["solver_sha256"]:
        raise ValueError("frozen solver source")
    args.out.mkdir(mode=0o700, exist_ok=False)
    write(
        args.out / "STARTED.json",
        {
            "pid": os.getpid(),
            "protocol_sha256": args.protocol_sha256,
            "training_executed": False,
        },
    )
    result = {
        "schema": "hepta.transport-ggn-numerical-gates.v1",
        "passed": False,
        "checks": [],
    }
    try:
        global torch, F, solver, core
        import numpy as np
        import torch
        from torch.nn import functional as F

        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_default_device("cpu")
        import transport_solver as solver

        source = Path(protocol["original_core"]["path"])
        if sha(source) != protocol["original_core"]["sha256"]:
            raise ValueError("native readout identity")
        spec = importlib.util.spec_from_file_location(
            "original_core_numeric_gate", source
        )
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        generator = torch.Generator(device="cpu").manual_seed(481716)
        w0 = torch.randn(5, 8, generator=generator, dtype=torch.float64)
        anchors = torch.randn(9, 5, generator=generator, dtype=torch.float64)
        keys = torch.randn(11, 5, generator=generator, dtype=torch.float64)
        text = torch.randn(6, 5, generator=generator, dtype=torch.float64)
        targets = torch.arange(11) % 6
        result["checks"].append(
            check_fixture(
                "deterministic_synthetic", w0, anchors, keys, text, targets, generator
            )
        )
        result["checks"].append(boundary_checks(generator))
        result["checks"].append(canonical_checks(generator))
        result["checks"].append(pcg_state_checks())
        entry = protocol["train_basis"]
        if sha(entry["path"]) != entry["sha256"]:
            raise ValueError("original train basis identity")
        with np.load(entry["path"], allow_pickle=False) as archive:
            values = {
                k: archive[k].copy()
                for k in ("train", "text", "train_y", "train_ids", "W0")
            }
        labels, ids = values["train_y"], values["train_ids"]
        protected = np.flatnonzero(labels // 6 >= 6)
        protected = protected[np.argsort(ids[protected], kind="stable")]
        chosen = np.random.default_rng(912731).choice(protected, 128, replace=False)
        chosen = chosen[np.argsort(ids[chosen], kind="stable")]
        keys_all, text = (
            torch.from_numpy(values["train"]).double(),
            torch.from_numpy(values["text"]).double(),
        )
        anchors = torch.cat((text, keys_all[chosen]))
        sampled = np.linspace(0, len(keys_all) - 1, 16, dtype=np.int64)
        targets = core.target_labels(torch.from_numpy(labels[sampled]), 0)
        result["checks"].append(
            check_fixture(
                "original_train_numeric_only",
                torch.from_numpy(values["W0"]).double(),
                anchors,
                keys_all[sampled],
                text,
                targets,
                generator,
            )
        )
        if (
            sha(entry["path"]) != entry["sha256"]
            or sha(source) != protocol["original_core"]["sha256"]
        ):
            raise ValueError("input/source changed during read-only gates")
        result["passed"] = all(
            v["passed"] for group in result["checks"] for v in group["checks"].values()
        )
        result.update(
            protocol_sha256=args.protocol_sha256,
            solver_sha256=protocol["solver_sha256"],
            gate_runner_sha256=protocol["gate_runner_sha256"],
            numerical_gate_count=sum(len(x["checks"]) for x in result["checks"]),
            training_executed=False,
            training_fit_stage_called=False,
            linear_solver_fixture_called=True,
            held_arrays_decoded=False,
            development_arrays_decoded=False,
            original_train_rows_loaded=len(keys_all),
            original_train_rows_in_derivative_fixture=len(sampled),
            labels_used_for_derivative_check=True,
            task_quality_scored=False,
            checkpoint_modified=False,
            python=sys.version,
            torch=torch.__version__,
            numpy=np.__version__,
            threads=torch.get_num_threads(),
        )
    except BaseException as error:
        result["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        result["wall_seconds_including_import_and_hash"] = time.perf_counter() - start
        result["maximum_resident_set_kib_linux"] = resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss
        write(args.out / "RESULT.json", result)
    print(
        json.dumps(
            {
                "passed": result["passed"],
                "checks": result["numerical_gate_count"],
                "result": str(args.out / "RESULT.json"),
            }
        ),
        flush=True,
    )
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
