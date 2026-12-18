"""Small frozen panel for aggregate J/count derivatives; preserve every run."""

import argparse
import hashlib
import json
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import torch
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from renewal_vjp.manual import RenewalProfile
from renewal_vjp.manual import evaluate as old_evaluate

from aggregate_renewal.forward import AggregateProfile, evaluate
from aggregate_renewal.manual import vjp
from aggregate_renewal.torch_bridge import AggregateIntensity


def profile_for(p, case, legacy=False):
    values = {
        key: p[key]
        for key in ("times", "nodes", "cutoff", "mass_tolerance", "array_budget_bytes")
    }
    values["refractory"] = case["refractory"]
    return (RenewalProfile if legacy else AggregateProfile)(**values)


def vector_for(p, case):
    return np.r_[
        case["boundary"],
        *[p[name] for name in ("initial_margin", "reset_margin", "drift", "sigma")],
    ]


def flat(gradient):
    return np.r_[
        gradient["boundary"],
        *[
            gradient[name]
            for name in ("initial_margin", "reset_margin", "drift", "sigma")
        ],
    ]


def inputs_for(vector):
    return [
        torch.tensor(value, dtype=torch.float64, requires_grad=True)
        for value in (vector[:-4], *vector[-4:])
    ]


def tape_for(profile, vector):
    return evaluate(profile, vector[:-4], *vector[-4:])


def values_for(tape, upstream):
    return np.array([upstream @ tape.intensity, tape.mean_count])


def close(p, name, actual, reference):
    return bool(
        np.all(
            np.abs(actual - reference)
            <= p[name + "_absolute_tolerance"]
            + p[name + "_relative_tolerance"] * np.abs(reference)
        )
    )


def case_check(p, case, emit):
    profile, vector = profile_for(p, case), vector_for(p, case)
    upstream = np.asarray(p["upstream"])
    tape = tape_for(profile, vector)
    adjoints = [vjp(tape, upstream), vjp(tape, count_upstream=1)]
    gradient = np.array([flat(a["gradients"]) for a in adjoints])
    weights = np.full(len(profile.times), profile.dt)
    weights[[0, -1]] *= 0.5
    old = old_evaluate(profile_for(p, case, True), vector[:-4], *vector[-4:])
    old_adjoints = [old.vjp(upstream), old.vjp(weights)]
    old_gradient = np.array([flat(a["gradients"]) for a in old_adjoints])
    new_values = np.r_[tape.intensity, tape.mean_count]
    old_values = np.r_[old.intensity, np.trapezoid(old.intensity, profile.times)]
    emit(
        "base_point",
        {
            "case": case["name"],
            "parameters": vector.tolist(),
            "aggregate_values": new_values.tolist(),
            "old_values": old_values.tolist(),
            "aggregate_jacobian": gradient.tolist(),
            "old_jacobian": old_gradient.tolist(),
        },
    )
    rows = []
    for step in p["central_difference_steps"]:
        finite, stencils = np.zeros_like(gradient), []
        for k in range(vector.size):
            delta = np.zeros_like(vector)
            delta[k] = step
            plus, minus = [
                values_for(tape_for(profile, vector + change), upstream)
                for change in (delta, -delta)
            ]
            finite[:, k] = (plus - minus) / (2 * step)
            data = {
                "step": step,
                "coordinate": k,
                "plus": plus.tolist(),
                "minus": minus.tolist(),
                "derivative": finite[:, k].tolist(),
            }
            stencils.append(data)
            emit("finite_difference", {"case": case["name"], **data})
        rows.append(
            {
                "step": step,
                "stencils": stencils,
                "jacobian": finite.tolist(),
                "maximum_absolute_error": float(np.max(abs(finite - gradient))),
                "passed": close(p, "finite_difference", gradient, finite),
            }
        )
    layer, bridge = AggregateIntensity(profile), []
    for objective in range(2):
        inputs = inputs_for(vector)
        loss = (
            (torch.as_tensor(upstream) * layer(*inputs)).sum()
            if objective == 0
            else layer.mean_count(*inputs)
        )
        parts = torch.autograd.grad(loss, inputs)
        bridge.append(np.concatenate([part.numpy().reshape(-1) for part in parts]))
    bridge = np.array(bridge)
    inv = p["invariances"]
    translated, compensated = vector.copy(), vector.copy()
    translated[:-4] += inv["boundary_shift"]
    compensated[:-4] += inv["drift_and_boundary_velocity_shift"] * profile.times
    compensated[-2] += inv["drift_and_boundary_velocity_shift"]
    invariant_errors = []
    for changed in (translated, compensated):
        moved = tape_for(profile, changed)
        invariant_errors.append(
            max(
                float(np.max(abs(moved.intensity - tape.intensity))),
                abs(moved.mean_count - tape.mean_count),
            )
        )
    identities = np.array(
        [gradient[:, :-4].sum(1), gradient[:, -2] + gradient[:, :-4] @ profile.times]
    )
    zero = np.zeros(len(profile.times))
    zero[0] = 1
    fixed_zero = bool(np.all(flat(vjp(tape, zero)["gradients"]) == 0))
    reset_ok = (
        abs(gradient[1, -3]) > 1e-6
        if case["reset_gradient_expected"]
        else bool(np.all(gradient[:, -3] == 0))
    )
    release = {"applicable": case["reset_gradient_expected"]}
    if case["reset_gradient_expected"]:
        indices = [profile.delay_steps + 1, profile.delay_steps + 2]
        reset_gradients = []
        for index in indices:
            weight = np.zeros(len(profile.times))
            weight[index] = 1
            reset_gradients.append(vjp(tape, weight)["gradients"]["reset_margin"])
        release.update(
            indices=indices,
            reset_gradients=reset_gradients,
            passed=reset_gradients[0] == 0 and abs(reset_gradients[1]) > 1e-6,
        )
    else:
        release["passed"] = True
    result = {
        "name": case["name"],
        "parameters": vector.tolist(),
        "values": values_for(tape, upstream).tolist(),
        "manual_jacobian": gradient.tolist(),
        "old_jacobian": old_gradient.tolist(),
        "finite_differences": rows,
        "torch_jacobian": bridge.tolist(),
        "old_forward_maximum_error": float(np.max(abs(new_values - old_values))),
        "old_gradient_maximum_error": float(np.max(abs(gradient - old_gradient))),
        "torch_maximum_error": float(np.max(abs(bridge - gradient))),
        "invariant_value_errors": invariant_errors,
        "gradient_identities": identities.tolist(),
        "reset_gradient_check": bool(reset_ok),
        "release_index_check": release,
        "fixed_zero_check": fixed_zero,
        "saved_density_bytes": adjoints[0]["saved_density_bytes"],
        "old_saved_mass_bytes": old_adjoints[0]["saved_mass_bytes"],
        "new_array_estimate_bytes": profile.estimated_array_bytes,
        "old_array_estimate_bytes": old.profile.estimated_array_bytes,
        "kernel_reverse_steps": [a["kernel_reverse_steps"] for a in adjoints],
        "additional_cohort_replays": [a["additional_cohort_replays"] for a in adjoints],
    }
    result["passed"] = bool(
        all(row["passed"] for row in rows)
        and close(p, "old_forward", new_values, old_values)
        and close(p, "old_gradient", gradient, old_gradient)
        and close(p, "bridge", bridge, gradient)
        and max(invariant_errors) <= inv["value_absolute_tolerance"]
        and np.max(abs(identities)) <= inv["gradient_identity_absolute_tolerance"]
        and reset_ok
        and release["passed"]
        and fixed_zero
        and adjoints[0]["saved_density_bytes"] == 8 * len(profile.times) * profile.nodes
    )
    return result


def direction_check(p, emit):
    case = p["cases"][0]
    profile, vector = profile_for(p, case), vector_for(p, case)
    tape = tape_for(profile, vector)
    upstream, eta = np.asarray(p["upstream"]), p["mixed_count_upstream"]
    mixed = flat(vjp(tape, upstream, eta)["gradients"])
    separated = flat(vjp(tape, upstream)["gradients"]) + eta * flat(
        vjp(tape, count_upstream=1)["gradients"]
    )
    direction = np.linspace(-0.7, 0.8, vector.size)
    direction /= np.linalg.norm(direction)
    analytic, rows = float(mixed @ direction), []
    for step in p["central_difference_steps"]:
        pair = [
            values_for(tape_for(profile, vector + sign * step * direction), upstream)
            @ np.array([1, eta])
            for sign in (1, -1)
        ]
        numeric = float((pair[0] - pair[1]) / (2 * step))
        row = {
            "step": step,
            "plus": float(pair[0]),
            "minus": float(pair[1]),
            "finite_difference": numeric,
            "absolute_error": abs(analytic - numeric),
            "passed": close(p, "finite_difference", analytic, numeric),
        }
        rows.append(row)
        emit("mixed_direction", row)
    return {
        "direction": direction.tolist(),
        "analytic": analytic,
        "rows": rows,
        "linearity_maximum_error": float(np.max(abs(mixed - separated))),
        "passed": all(row["passed"] for row in rows)
        and close(p, "bridge", mixed, separated),
    }


def contract_checks(p):
    case = p["cases"][0]
    profile, vector = profile_for(p, case), vector_for(p, case)
    tape, layer = tape_for(profile, vector), AggregateIntensity(profile)
    rows = []

    def reject(name, action, exception, fragment=None):
        try:
            action()
        except Exception as error:  # noqa: BLE001 - record the precise rejection
            rows.append(
                {
                    "name": name,
                    "exception_type": type(error).__name__,
                    "message": str(error),
                    "passed": isinstance(error, exception)
                    and (fragment is None or fragment in str(error)),
                }
            )
        else:
            rows.append({"name": name, "passed": False, "message": "not rejected"})

    reject("upstream_shape", lambda: vjp(tape, np.ones(2)), ValueError)
    reject(
        "nonfinite_count", lambda: vjp(tape, count_upstream=float("nan")), ValueError
    )
    reject(
        "non_fp64_boundary",
        lambda: layer(torch.tensor(vector[:-4], dtype=torch.float32), *vector[-4:]),
        ValueError,
    )

    def mutation():
        inputs = inputs_for(vector)
        loss = layer.mean_count(*inputs)
        with torch.no_grad():
            inputs[0].add_(0.01)
        loss.backward()

    def second_derivative():
        inputs = inputs_for(vector)
        loss = layer.mean_count(*inputs)
        first = torch.autograd.grad(loss, inputs, create_graph=True)
        torch.autograd.grad(sum(g.square().sum() for g in first), inputs)

    reject("input_version", mutation, RuntimeError, "version")
    reject("second_derivative", second_derivative, RuntimeError)
    return {"checks": rows, "passed": all(row["passed"] for row in rows)}


def one_step(p):
    spec = p["one_step_torch"]
    case = next(case for case in p["cases"] if case["name"] == spec["case"])
    profile, vector = profile_for(p, case), vector_for(p, case)
    target_vector = vector.copy()
    target_vector[-3] = spec["target_reset_margin"]
    target = tape_for(profile, target_vector).mean_count
    layer, inputs = AggregateIntensity(profile), inputs_for(vector)
    optimizer = torch.optim.SGD([inputs[2]], lr=spec["learning_rate"])
    before = layer.mean_count(*inputs)
    loss = 0.5 * (before - target) ** 2
    optimizer.zero_grad()
    loss.backward()
    gradient = float(inputs[2].grad)
    optimizer.step()
    after = layer.mean_count(*inputs)
    after_loss = 0.5 * (after - target) ** 2
    result = {
        "target": target,
        "before_count": float(before.detach()),
        "after_count": float(after.detach()),
        "before_loss": float(loss.detach()),
        "after_loss": float(after_loss.detach()),
        "loss_reset_gradient": gradient,
        "before_reset": float(vector[-3]),
        "after_reset": float(inputs[2].detach()),
    }
    result["passed"] = bool(
        np.isfinite(list(result.values())).all()
        and result["after_reset"] > 0
        and result["after_loss"] < result["before_loss"]
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    # Atomic reservation occurs before reading any test input or running a case.
    # An existing directory or regular file is rejected and never overwritten.
    args.output_dir.mkdir(parents=True, exist_ok=False)
    doc = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "stages": [],
        "passed": False,
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "torch": torch.__version__,
            "bytecode_disabled": sys.dont_write_bytecode,
            "requested_threads": 1,
        },
    }
    frozen = None

    def save(name):
        path = args.output_dir / name
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
        temp.replace(path)

    def emit(kind, data):
        doc["stages"].append({"kind": kind, "data": data})
        save("partial.json")
        print(json.dumps({"stage": len(doc["stages"]), "kind": kind}), flush=True)

    def source_hashes():
        return {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in frozen["source_sha256"]
        }

    emit("output_reserved", {"source_commit": args.source_commit})
    try:
        p = json.loads((HERE / "vjp_protocol_v1.json").read_text())
        frozen = json.loads((HERE / "vjp_frozen_sources.json").read_text())
        doc["protocol"] = p
        doc["source_before"] = source_hashes()
        if doc["source_before"] != frozen["source_sha256"]:
            raise RuntimeError("frozen source manifest mismatch")
        if not sys.dont_write_bytecode:
            raise RuntimeError("run this qualification with Python -B")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        doc["runtime"]["actual_torch_threads"] = torch.get_num_threads()
        with threadpool_limits(limits=1):
            doc["cases"] = []
            for case in p["cases"]:
                result = case_check(p, case, emit)
                doc["cases"].append(result)
                emit(
                    "case_complete", {"name": case["name"], "passed": result["passed"]}
                )
            doc["direction"] = direction_check(p, emit)
            doc["contracts"] = contract_checks(p)
            emit("contracts_complete", doc["contracts"])
            doc["one_step"] = one_step(p)
            emit("one_step_complete", doc["one_step"])
        doc["passed"] = bool(
            all(case["passed"] for case in doc["cases"])
            and all(
                doc[name]["passed"] for name in ("direction", "contracts", "one_step")
            )
        )
    except Exception as error:  # noqa: BLE001 - preserve failures without retuning
        doc["exception"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    doc["source_unchanged"] = False
    if frozen is not None:
        try:
            doc["source_after"] = source_hashes()
            doc["source_unchanged"] = doc.get("source_before") == doc["source_after"]
        except OSError as error:
            doc["source_after_error"] = {
                "type": type(error).__name__,
                "message": str(error),
            }
    doc["passed"] = bool(doc["passed"] and doc["source_unchanged"])
    doc["finished_utc"] = datetime.now(UTC).isoformat()
    save("summary.json")
    print(
        json.dumps({"passed": doc["passed"], "output_dir": str(args.output_dir)}),
        flush=True,
    )
    return 0 if doc["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
