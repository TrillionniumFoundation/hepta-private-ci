"""Frozen small panel for the new cusp adjoint; retain failed evidence."""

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
from renewal_cusp.cusp import renewal_cusp

from renewal_cusp_vjp.manual import RenewalProfile, evaluate
from renewal_cusp_vjp.torch_bridge import CuspRenewal
from renewal_cusp_vjp.verify_extraction import verify


def profile_for(p, case, **changes):
    values = {
        key: p[key]
        for key in ("times", "nodes", "cutoff", "mass_tolerance", "array_budget_bytes")
    }
    values["refractory"] = case["refractory"]
    values.update(changes)
    return RenewalProfile(**values)


def vector_for(p, case):
    return np.r_[
        case["boundary"],
        *[p[key] for key in ("initial_margin", "reset_margin", "drift", "sigma")],
    ]


def tape_for(profile, vector):
    return evaluate(profile, vector[:-4], *vector[-4:])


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


def values_for(tape, upstream):
    return np.array([upstream @ tape.intensity, tape.mean_count])


def close_fd(p, actual, reference):
    return bool(
        np.all(
            np.abs(actual - reference)
            <= p["finite_difference_absolute_tolerance"]
            + p["finite_difference_relative_tolerance"] * np.abs(reference)
        )
    )


def case_check(p, case, emit):
    profile, vector = profile_for(p, case), vector_for(p, case)
    upstream = np.asarray(p["upstream"])
    tape = tape_for(profile, vector)
    adjoints = [tape.vjp(upstream), tape.vjp(count_upstream=1.0)]
    gradient = np.array([flat(a["gradients"]) for a in adjoints])
    reference = renewal_cusp(
        profile.times,
        vector[:-4],
        *vector[-4:],
        profile.refractory,
        nodes=profile.nodes,
        cutoff=profile.cutoff,
        mass_tolerance=profile.mass_tolerance,
    )
    forward_error = max(
        float(np.max(abs(tape.intensity - reference["event_intensity"]))),
        abs(tape.mean_count - reference["mean_count"]),
    )
    rows = []
    for step in p["central_difference_steps"]:
        finite, stencils = np.zeros_like(gradient), []
        for k in range(vector.size):
            delta = np.zeros_like(vector)
            delta[k] = step
            plus, minus = [
                values_for(tape_for(profile, vector + d), upstream)
                for d in (delta, -delta)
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
                "passed": close_fd(p, gradient, finite),
            }
        )
    layer, bridge = CuspRenewal(profile), []
    for objective in range(2):
        inputs = inputs_for(vector)
        intensity, count = layer(*inputs)
        loss = (
            (torch.as_tensor(upstream) * intensity).sum() if objective == 0 else count
        )
        parts = torch.autograd.grad(loss, inputs)
        bridge.append(np.concatenate([part.numpy().reshape(-1) for part in parts]))
    bridge = np.array(bridge)
    bridge_ok = bool(
        np.all(
            abs(bridge - gradient)
            <= p["bridge_absolute_tolerance"]
            + p["bridge_relative_tolerance"] * abs(gradient)
        )
    )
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
    if case["name"] == "flat_no_reset":
        special = {
            "beta_exactly_zero": bool(np.all(tape.beta == 0)),
            "reset_gradients_exactly_zero": bool(np.all(gradient[:, -3] == 0)),
            "recursive_beta_exactly_zero": bool(
                np.all(adjoints[1]["beta_recursive_adjoint"] == 0)
            ),
            "direct_count_boundary_chain_magnitude": float(
                np.max(abs(adjoints[1]["beta_chain_boundary"]))
            ),
        }
        special_ok = (
            all(special[key] for key in list(special)[:3])
            and special["direct_count_boundary_chain_magnitude"] > 1e-6
        )
    else:
        special = {
            "recursive_beta_magnitude": float(
                np.max(abs(adjoints[0]["beta_recursive_adjoint"]))
            ),
            "count_reset_gradient_magnitude": abs(float(gradient[1, -3])),
        }
        special_ok = all(value > 1e-6 for value in special.values())
    passed = (
        forward_error <= p["bridge_absolute_tolerance"]
        and all(r["passed"] for r in rows)
        and bridge_ok
        and max(invariant_errors) <= inv["value_absolute_tolerance"]
        and np.max(abs(identities)) <= inv["gradient_identity_absolute_tolerance"]
        and special_ok
    )
    return {
        "name": case["name"],
        "parameters": vector.tolist(),
        "values": values_for(tape, upstream).tolist(),
        "manual_jacobian": gradient.tolist(),
        "finite_differences": rows,
        "forward_reference_error": forward_error,
        "torch_jacobian": bridge.tolist(),
        "torch_maximum_error": float(np.max(abs(bridge - gradient))),
        "invariant_value_errors": invariant_errors,
        "gradient_identities": identities.tolist(),
        "special": special,
        "beta": tape.beta.tolist(),
        "beta_adjoints": [a["beta_adjoint"].tolist() for a in adjoints],
        "count_beta_boundary_chain": adjoints[1]["beta_chain_boundary"].tolist(),
        "saved_mass_bytes": adjoints[0]["saved_mass_bytes"],
        "estimated_array_bytes": tape.estimated_array_bytes,
        "passed": bool(passed),
    }


def direction_check(p, emit):
    spec, case = p["directional"], p["cases"][0]
    times = np.linspace(0, p["times"][-1], spec["intervals"] + 1)
    profile = profile_for(p, case, times=times, nodes=spec["nodes"])
    vector = np.r_[
        np.interp(times, p["times"], case["boundary"]), vector_for(p, case)[-4:]
    ]
    upstream = np.cos(0.7 * np.arange(len(times)))
    direction = np.sin(np.arange(len(vector)) + 0.4) / np.sqrt(len(vector))
    tape = tape_for(profile, vector)
    analytic = float(
        flat(tape.vjp(upstream, spec["count_upstream"])["gradients"]) @ direction
    )
    rows = []
    for step in p["central_difference_steps"]:
        pair = []
        for sign in (1, -1):
            moved = tape_for(profile, vector + sign * step * direction)
            pair.append(
                float(
                    upstream @ moved.intensity
                    + spec["count_upstream"] * moved.mean_count
                )
            )
        derivative = (pair[0] - pair[1]) / (2 * step)
        rows.append(
            {
                "step": step,
                "plus": pair[0],
                "minus": pair[1],
                "derivative": derivative,
                "absolute_error": abs(derivative - analytic),
                "passed": close_fd(p, analytic, derivative),
            }
        )
        emit("directional_difference", rows[-1])
    inputs = inputs_for(vector)
    intensity, count = CuspRenewal(profile)(*inputs)
    loss = (torch.as_tensor(upstream) * intensity).sum() + spec[
        "count_upstream"
    ] * count
    parts = torch.autograd.grad(loss, inputs)
    torch_direction = float(
        np.concatenate([g.numpy().reshape(-1) for g in parts]) @ direction
    )
    bridge_ok = abs(torch_direction - analytic) <= p["bridge_absolute_tolerance"] + p[
        "bridge_relative_tolerance"
    ] * abs(analytic)
    return {
        "parameters": vector.tolist(),
        "direction": direction.tolist(),
        "analytic": analytic,
        "torch_direction": torch_direction,
        "differences": rows,
        "passed": all(row["passed"] for row in rows) and bridge_ok,
    }


def contracts(p):
    case = p["cases"][0]
    profile, vector = profile_for(p, case), vector_for(p, case)
    rows = []

    def rejection(name, call, expected, message_fragment=None):
        try:
            call()
            rows.append({"name": name, "passed": False, "error": "accepted"})
        except Exception as error:  # noqa: BLE001 - retain unexpected contract failures
            correct = isinstance(error, expected) and (
                message_fragment is None or message_fragment in str(error)
            )
            rows.append(
                {
                    "name": name,
                    "passed": correct,
                    "exception_type": type(error).__name__,
                    "message": str(error),
                }
            )

    rejection(
        "additional_workspace_budget",
        lambda: tape_for(
            profile_for(p, case, array_budget_bytes=profile.estimated_array_bytes),
            vector,
        ),
        MemoryError,
        "cusp array estimate",
    )
    for name, value in (
        ("times", p["times"]),
        ("refractory", case["refractory"]),
        ("cutoff", p["cutoff"]),
    ):
        rejection(
            "trainable_" + name,
            lambda name=name, value=value: profile_for(
                p,
                case,
                **{name: torch.tensor(value, dtype=torch.float64, requires_grad=True)},
            ),
            ValueError,
        )
    negative = vector.copy()
    negative[1] -= 1
    rejection(
        "negative_weights",
        lambda: tape_for(profile, negative),
        ArithmeticError,
        "negative cusp-corrected",
    )
    layer = CuspRenewal(profile)

    def mutation():
        inputs = inputs_for(vector)
        count = layer.mean_count(*inputs)
        with torch.no_grad():
            inputs[0].add_(0.01)
        count.backward()

    def second_derivative():
        inputs = inputs_for(vector)
        count = layer.mean_count(*inputs)
        first = torch.autograd.grad(count, inputs, create_graph=True)
        torch.autograd.grad(sum(g.square().sum() for g in first), inputs)

    rejection("input_version", mutation, RuntimeError, "version")
    rejection("second_derivative", second_derivative, RuntimeError)
    return {"checks": rows, "passed": all(row["passed"] for row in rows)}


def one_step(p):
    case, spec = p["cases"][0], p["one_step_torch"]
    profile, vector = profile_for(p, case), vector_for(p, case)
    target_vector = vector.copy()
    target_vector[-3] = spec["target_reset_margin"]
    target = tape_for(profile, target_vector).mean_count
    layer, inputs = CuspRenewal(profile), inputs_for(vector)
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
        all(np.isfinite(value) for value in result.values())
        and result["after_reset"] > 0
        and result["after_loss"] < result["before_loss"]
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, default=HERE / "results/run_v1.json")
    args = parser.parse_args()
    p = json.loads((HERE / "protocol_v1.json").read_text())
    frozen = json.loads((HERE / "frozen_sources.json").read_text())

    def source_hashes():
        return {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in frozen["source_sha256"]
        }

    doc = {
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "protocol": p,
        "source_before": source_hashes(),
        "stages": [],
        "passed": False,
    }
    doc["runtime"] = {
        "python": sys.version,
        "numpy": np.__version__,
        "torch": torch.__version__,
        "bytecode_disabled": sys.dont_write_bytecode,
        "requested_threads": 1,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save(path):
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
        temp.replace(path)

    def emit(kind, data):
        doc["stages"].append({"kind": kind, "data": data})
        save(args.output.with_suffix(".partial.json"))
        print(json.dumps({"stage": len(doc["stages"]), "kind": kind}), flush=True)

    emit("started", {"source_commit": args.source_commit})
    try:
        if doc["source_before"] != frozen["source_sha256"]:
            raise RuntimeError("frozen source manifest mismatch")
        doc["extraction"] = verify()
        if not doc["extraction"]["passed"]:
            raise RuntimeError("controlled extraction identity failed")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        with threadpool_limits(limits=1):
            doc["cases"] = []
            for case in p["cases"]:
                result = case_check(p, case, emit)
                doc["cases"].append(result)
                emit(
                    "case_complete", {"name": case["name"], "passed": result["passed"]}
                )
            doc["direction"] = direction_check(p, emit)
            doc["contracts"] = contracts(p)
            doc["one_step"] = one_step(p)
        doc["passed"] = bool(
            all(case["passed"] for case in doc["cases"])
            and all(
                doc[name]["passed"] for name in ("direction", "contracts", "one_step")
            )
        )
    except Exception as error:  # noqa: BLE001 - preserve partial evidence and traceback
        doc["exception"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    doc["source_after"] = source_hashes()
    doc["source_unchanged"] = doc["source_before"] == doc["source_after"]
    doc["passed"] = doc["passed"] and doc["source_unchanged"]
    doc["finished_utc"] = datetime.now(UTC).isoformat()
    save(args.output)
    print(json.dumps({"passed": doc["passed"], "output": str(args.output)}), flush=True)
    return 0 if doc["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
