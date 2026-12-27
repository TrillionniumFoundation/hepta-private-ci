"""Frozen finite-difference, invariance, bridge and local-learning checks."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import traceback

import numpy as np
import torch
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from renewal_vjp.manual import RenewalProfile, evaluate
from renewal_vjp.torch_bridge import RenewalIntensity


def profile_for(p, **changes):
    values = {
        key: p[key]
        for key in [
            "times",
            "refractory",
            "nodes",
            "cutoff",
            "mass_tolerance",
            "array_budget_bytes",
        ]
    }
    values.update(changes)
    return RenewalProfile(**values)


def vector_for(p, case):
    return np.r_[
        case["boundary"],
        *[p[key] for key in ["initial_margin", "reset_margin", "drift", "sigma"]],
    ]


def tape_for(profile, vector):
    return evaluate(profile, vector[:-4], *vector[-4:])


def flatten(g):
    return np.r_[
        g["boundary"], g["initial_margin"], g["reset_margin"], g["drift"], g["sigma"]
    ]


def inputs_for(vector):
    return [
        torch.tensor(value, dtype=torch.float64, requires_grad=True)
        for value in [vector[:-4], *vector[-4:]]
    ]


def mean_weights(profile):
    weights = np.full(len(profile.times), profile.dt)
    weights[[0, -1]] *= 0.5
    return weights


def close_fd(p, actual, reference):
    return bool(
        np.all(
            np.abs(actual - reference)
            <= p["finite_difference_absolute_tolerance"]
            + p["finite_difference_relative_tolerance"] * np.abs(reference)
        )
    )


def case_check(p, case, emit):
    profile, vector = profile_for(p), vector_for(p, case)
    weights = np.array([p["upstream"], mean_weights(profile)])
    tape = tape_for(profile, vector)
    adjoints = [tape.vjp(w) for w in weights]
    gradient = np.array([flatten(x["gradients"]) for x in adjoints])
    rows = []
    for step in p["central_difference_steps"]:
        finite = np.zeros_like(gradient)
        stencils = []
        for coordinate in range(vector.size):
            increment = np.zeros_like(vector)
            increment[coordinate] = step
            positive = weights @ tape_for(profile, vector + increment).intensity
            negative = weights @ tape_for(profile, vector - increment).intensity
            finite[:, coordinate] = (positive - negative) / (2 * step)
            data = {
                "step": step,
                "coordinate": coordinate,
                "positive": positive.tolist(),
                "negative": negative.tolist(),
                "derivative": finite[:, coordinate].tolist(),
            }
            stencils.append(data)
            emit("finite_difference", {"case": case["name"], **data})
        rows.append(
            {
                "step": step,
                "jacobian": finite.tolist(),
                "stencils": stencils,
                "maximum_absolute_error": float(np.max(abs(gradient - finite))),
                "passed": close_fd(p, gradient, finite),
            }
        )
    layer = RenewalIntensity(profile)
    torch_gradient, torch_values = [], []
    for w in weights:
        inputs = inputs_for(vector)
        loss = (torch.tensor(w) * layer(*inputs)).sum()
        parts = torch.autograd.grad(loss, inputs)
        torch_gradient.append(np.concatenate([x.numpy().reshape(-1) for x in parts]))
        torch_values.append(float(loss.detach()))
    torch_error = np.abs(np.array(torch_gradient) - gradient)
    torch_passed = bool(
        np.all(
            torch_error
            <= p["torch_manual_absolute_tolerance"]
            + p["torch_manual_relative_tolerance"] * abs(gradient)
        )
    )
    invariance = p["invariances"]
    shifted = vector.copy()
    shifted[:-4] += invariance["boundary_constant_shift"]
    compensated = vector.copy()
    change = invariance["drift_and_boundary_velocity_shift"]
    compensated[:-4] += change * profile.times
    compensated[-2] += change
    value_errors = [
        float(np.max(abs(tape_for(profile, v).intensity - tape.intensity)))
        for v in [shifted, compensated]
    ]
    identities = np.array(
        [gradient[:, :-4].sum(1), gradient[:, -2] + gradient[:, :-4] @ profile.times]
    )
    invariant_passed = (
        max(value_errors) <= invariance["value_absolute_tolerance"]
        and np.max(abs(identities))
        <= invariance["gradient_identity_absolute_tolerance"]
    )
    live_reset = abs(gradient[1, -3]) > 1e-6
    return {
        "name": case["name"],
        "parameters": vector.tolist(),
        "weights": weights.tolist(),
        "intensity": tape.intensity.tolist(),
        "manual_jacobian": gradient.tolist(),
        "finite_differences": rows,
        "torch_jacobian": np.array(torch_gradient).tolist(),
        "torch_objectives": torch_values,
        "manual_objectives": (weights @ tape.intensity).tolist(),
        "torch_manual_maximum_absolute_error": float(torch_error.max()),
        "invariance_value_errors": value_errors,
        "gradient_identities": identities.tolist(),
        "live_reset_gradient": bool(live_reset),
        "saved_mass_bytes": adjoints[0]["saved_mass_bytes"],
        "estimated_array_bytes": profile.estimated_array_bytes,
        "passed": bool(
            all(r["passed"] for r in rows)
            and torch_passed
            and invariant_passed
            and live_reset
        ),
    }


def refined_check(p):
    spec = p["refined_directional_case"]
    case = next(c for c in p["cases"] if c["name"] == spec["case"])
    times = np.linspace(0, p["times"][-1], spec["intervals"] + 1)
    profile = profile_for(p, times=times, nodes=spec["nodes"])
    vector = np.r_[
        np.interp(times, p["times"], case["boundary"]), vector_for(p, case)[-4:]
    ]
    direction = np.sin(np.arange(vector.size) + 0.4) / np.sqrt(vector.size)
    weights = np.cos(0.7 * np.arange(len(times)))
    adjoint = tape_for(profile, vector).vjp(weights)
    gradient = flatten(adjoint["gradients"])
    actual = float(gradient @ direction)
    rows = []
    for step in p["central_difference_steps"]:
        positive = float(
            weights @ tape_for(profile, vector + step * direction).intensity
        )
        negative = float(
            weights @ tape_for(profile, vector - step * direction).intensity
        )
        finite = (positive - negative) / (2 * step)
        rows.append(
            {
                "step": step,
                "positive": positive,
                "negative": negative,
                "finite_difference": finite,
                "absolute_error": abs(actual - finite),
                "passed": close_fd(p, actual, finite),
            }
        )
    return {
        "parameters": vector.tolist(),
        "times": times.tolist(),
        "nodes": profile.nodes,
        "upstream": weights.tolist(),
        "direction": direction.tolist(),
        "manual_vjp": gradient.tolist(),
        "analytic_directional_derivative": actual,
        "stencils": rows,
        "saved_mass_bytes": adjoint["saved_mass_bytes"],
        "estimated_array_bytes": profile.estimated_array_bytes,
        "passed": all(r["passed"] for r in rows),
    }


def contracts(p):
    rows = []

    def rejected(name, operation, exception):
        try:
            operation()
            rows.append(
                {"name": name, "passed": False, "reason": "unexpected acceptance"}
            )
        except exception as error:
            rows.append(
                {
                    "name": name,
                    "passed": True,
                    "exception": type(error).__name__,
                    "message": str(error),
                }
            )

    rejected(
        "array_budget",
        lambda: profile_for(p, times=np.linspace(0, 0.8, 129), array_budget_bytes=64),
        MemoryError,
    )
    rejected(
        "trainable_times",
        lambda: profile_for(p, times=torch.tensor(p["times"], requires_grad=True)),
        ValueError,
    )
    rejected(
        "trainable_refractory",
        lambda: profile_for(
            p, refractory=torch.tensor(p["refractory"], requires_grad=True)
        ),
        ValueError,
    )
    profile, vector = profile_for(p), vector_for(p, p["cases"][0])
    inputs = inputs_for(vector)
    value = RenewalIntensity(profile)(*inputs).sum()
    with torch.no_grad():
        inputs[0].add_(0.001)
    rejected(
        "input_version_counter",
        lambda: torch.autograd.grad(value, inputs),
        RuntimeError,
    )
    no_release = profile_for(p, refractory=1.0)
    gradient = tape_for(no_release, vector).vjp(mean_weights(no_release))["gradients"][
        "reset_margin"
    ]
    rows.append(
        {
            "name": "no_release_reset_gradient",
            "gradient": gradient,
            "passed": gradient == 0.0,
        }
    )
    return {"records": rows, "passed": all(r["passed"] for r in rows)}


def training_smoke(p):
    spec, case = p["one_step_torch_loop"], p["cases"][0]
    profile, target_vector = profile_for(p), vector_for(p, case)
    target_vector[-3] = spec["target_reset_margin"]
    target = float(mean_weights(profile) @ tape_for(profile, target_vector).intensity)
    layer = RenewalIntensity(profile)
    boundary = torch.tensor(case["boundary"], dtype=torch.float64)
    reset = torch.tensor(p["reset_margin"], dtype=torch.float64, requires_grad=True)
    mean = layer.mean_count(
        boundary, p["initial_margin"], reset, p["drift"], p["sigma"]
    )
    loss = 0.5 * (mean - target).square()
    gradient = float(torch.autograd.grad(loss, reset)[0])
    updated = float(reset.detach()) - spec["learning_rate"] * gradient
    with torch.no_grad():
        after_mean = float(
            layer.mean_count(
                boundary, p["initial_margin"], updated, p["drift"], p["sigma"]
            )
        )
    after_loss = 0.5 * (after_mean - target) ** 2
    return {
        "target": target,
        "before_mean": float(mean.detach()),
        "before_loss": float(loss.detach()),
        "gradient": gradient,
        "updated_reset_margin": updated,
        "after_mean": after_mean,
        "after_loss": after_loss,
        "passed": bool(
            updated > 0
            and np.isfinite(after_loss)
            and after_loss < float(loss.detach())
        ),
        "scope": "one scalar update in a known fixed family; no speed claim",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(
        c not in "0123456789abcdef" for c in args.source_commit
    ):
        raise ValueError("full source commit SHA is required")
    if not sys.dont_write_bytecode:
        raise ValueError(
            "run qualification with python -B or PYTHONDONTWRITEBYTECODE=1"
        )
    partial = args.output.with_suffix(".partial.json")
    if args.output.exists() or partial.exists():
        raise FileExistsError("preserve prior evidence; select a new output")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    p = json.loads((HERE / "protocol_v1.json").read_text())
    sources = [
        HERE / name
        for name in [
            "__init__.py",
            "manual.py",
            "torch_bridge.py",
            "qualify.py",
            "protocol_v1.json",
        ]
    ]
    sources += [ROOT / "renewal_transport.py", ROOT / "moving_boundary.py"]

    def hashes():
        return {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sources
        }

    before = hashes()
    torch.set_num_threads(1)
    report = {
        "schema": p["schema"],
        "source_commit": args.source_commit,
        "protocol": p,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256_before": before,
        "versions": {"numpy": np.__version__, "torch": torch.__version__},
        "thread_configuration": {
            "torch": torch.get_num_threads(),
            "threadpool_limits": 1,
            "bytecode_disabled": sys.dont_write_bytecode,
        },
        "cases": [],
        "completed_stages": [],
        "passed": False,
    }

    def emit(stage, data):
        report["completed_stages"].append({"stage": stage, "data": data})
        temporary = partial.with_suffix(".tmp.json")
        temporary.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
        temporary.replace(partial)
        print(
            json.dumps({"stage": stage, "completed": len(report["completed_stages"])}),
            flush=True,
        )

    emit("started", {})
    try:
        with threadpool_limits(limits=1):
            for case in p["cases"]:
                report["cases"].append(case_check(p, case, emit))
                emit(
                    "case_complete",
                    {"name": case["name"], "passed": report["cases"][-1]["passed"]},
                )
            report["refined_direction"] = refined_check(p)
            emit("refined_direction_complete", report["refined_direction"])
            report["contracts"] = contracts(p)
            emit("contracts_complete", report["contracts"])
            report["training_smoke"] = training_smoke(p)
            emit("training_smoke_complete", report["training_smoke"])
        report["passed"] = (
            all(r["passed"] for r in report["cases"])
            and report["refined_direction"]["passed"]
            and report["contracts"]["passed"]
            and report["training_smoke"]["passed"]
        )
    except Exception as error:
        report["exception"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    report["source_sha256_after"] = hashes()
    report["source_unchanged"] = before == report["source_sha256_after"]
    report["passed"] = report["passed"] and report["source_unchanged"]
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps({"passed": report["passed"], "output": str(args.output)}), flush=True
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
