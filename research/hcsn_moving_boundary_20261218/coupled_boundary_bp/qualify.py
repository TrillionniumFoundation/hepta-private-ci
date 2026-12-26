"""Frozen qualification for the eight-parameter two-layer boundary composition."""

import argparse
import hashlib
import json
import math
import sys
import traceback
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from coupled_boundary_bp.model import CoupledBoundary


def jacobian(model, parameters, feature, mode):
    rows, values = [], None
    for output in range(2):
        point = torch.tensor(parameters, dtype=torch.float64, requires_grad=True)
        prediction = model.output_for(point, feature, mode)
        derivative = torch.autograd.grad(prediction[output], point)[0]
        rows.append(derivative.detach().numpy().copy())
        values = prediction.detach().numpy().copy()
    return values, np.asarray(rows)


def feature_check(model, p, feature, emit):
    initial = np.asarray(p["initial_parameters"])
    values, analytic = jacobian(model, initial, feature, "full")
    numpy_values = model.numpy_output(initial, feature)
    controls = {}
    for mode in ("detach_messages", "detach_second_margin"):
        control_values, control_gradient = jacobian(model, initial, feature, mode)
        controls[mode] = {
            "values": control_values.tolist(),
            "forward_maximum_difference": float(np.max(abs(control_values - values))),
            "jacobian": control_gradient.tolist(),
            "maximum_gradient_difference": float(
                np.max(abs(control_gradient - analytic))
            ),
            "first_layer_exact_zero": bool(np.all(control_gradient[:, :4] == 0)),
            "first_layer_maximum_difference": float(
                np.max(abs(control_gradient[:, :4] - analytic[:, :4]))
            ),
        }
    emit(
        "feature_base",
        {
            "feature": feature,
            "parameters": initial.tolist(),
            "torch_values": values.tolist(),
            "numpy_values": numpy_values.tolist(),
            "jacobian": analytic.tolist(),
            "controls": controls,
        },
    )
    rows = []
    spec = p["finite_difference"]
    for step in spec["steps"]:
        finite, stencils = np.zeros_like(analytic), []
        for coordinate in range(8):
            delta = np.zeros(8)
            delta[coordinate] = step
            plus = model.numpy_output(initial + delta, feature)
            minus = model.numpy_output(initial - delta, feature)
            finite[:, coordinate] = (plus - minus) / (2 * step)
            row = {
                "step": step,
                "coordinate": coordinate,
                "plus": plus.tolist(),
                "minus": minus.tolist(),
                "derivative": finite[:, coordinate].tolist(),
            }
            stencils.append(row)
            emit("finite_difference", {"feature": feature, **row})
        tolerance = spec["absolute_tolerance"] + spec["relative_tolerance"] * np.abs(
            finite
        )
        rows.append(
            {
                "step": step,
                "jacobian": finite.tolist(),
                "stencils": stencils,
                "maximum_absolute_error": float(np.max(abs(finite - analytic))),
                "passed": bool(
                    np.isfinite(finite).all()
                    and np.isfinite(analytic).all()
                    and np.all(abs(finite - analytic) <= tolerance)
                ),
            }
        )
    return {
        "feature": feature,
        "torch_values": values.tolist(),
        "numpy_values": numpy_values.tolist(),
        "torch_numpy_maximum_difference": float(np.max(abs(values - numpy_values))),
        "jacobian": analytic.tolist(),
        "finite_differences": rows,
        "controls": controls,
        "passed": all(row["passed"] for row in rows),
    }


def negative_controls(p, cases):
    spec = p["negative_controls"]
    message_rows = [case["controls"]["detach_messages"] for case in cases]
    margin_rows = [case["controls"]["detach_second_margin"] for case in cases]
    zero = all(row["first_layer_exact_zero"] for row in message_rows)
    message_difference = max(
        row["first_layer_maximum_difference"] for row in message_rows
    )
    margin_difference = max(row["maximum_gradient_difference"] for row in margin_rows)
    return {
        "all_detached_message_first_layer_derivatives_zero": zero,
        "message_first_layer_maximum_difference": message_difference,
        "second_margin_maximum_difference": margin_difference,
        "detach_message_forward_maximum_difference": max(
            row["forward_maximum_difference"] for row in message_rows
        ),
        "detach_margin_forward_maximum_difference": max(
            row["forward_maximum_difference"] for row in margin_rows
        ),
        "passed": bool(
            zero
            and message_difference
            > spec["detach_both_messages"]["minimum_full_gradient_difference"]
            and margin_difference
            > spec["detach_second_initial_theta0_only"][
                "minimum_full_gradient_difference"
            ]
        ),
    }


def train_check(model, p, emit):
    spec = p["training"]
    teacher = np.asarray(p["teacher_parameters"], dtype=np.float64)
    train_truth = np.array([model.numpy_output(teacher, z) for z in spec["features"]])
    heldout_truth = np.array(
        [model.numpy_output(teacher, z) for z in spec["heldout_features"]]
    )
    emit(
        "teacher_targets",
        {
            "parameters": teacher.tolist(),
            "train_features": spec["features"],
            "heldout_features": spec["heldout_features"],
            "train_targets": train_truth.tolist(),
            "heldout_targets": heldout_truth.tolist(),
        },
    )
    targets = torch.tensor(train_truth, dtype=torch.float64)
    heldout_targets = torch.tensor(heldout_truth, dtype=torch.float64)
    optimizer = torch.optim.SGD(
        [model.p],
        lr=spec["learning_rate"],
        momentum=spec["momentum"],
        weight_decay=spec["weight_decay"],
    )
    history = []
    initial = model.p.detach().numpy().copy()
    for step in range(spec["steps"] + 1):
        predictions = model.batch(spec["features"])
        loss = 0.5 * (predictions - targets).square().mean()
        with torch.no_grad():
            heldout = model.batch(spec["heldout_features"])
            heldout_loss = 0.5 * (heldout - heldout_targets).square().mean()
        row = {
            "step": step,
            "parameters": model.p.detach().numpy().copy().tolist(),
            "train_predictions": predictions.detach().numpy().copy().tolist(),
            "heldout_predictions": heldout.detach().numpy().copy().tolist(),
            "train_loss": float(loss.detach()),
            "heldout_loss": float(heldout_loss),
        }
        finite = bool(
            torch.isfinite(loss)
            and torch.isfinite(heldout_loss)
            and torch.isfinite(predictions).all()
            and torch.isfinite(heldout).all()
            and torch.isfinite(model.p).all()
        )
        row["finite"] = finite
        if step < spec["steps"]:
            emit("training_prediction", dict(row))
            if not finite:
                raise ArithmeticError(
                    "nonfinite training value before the fixed update"
                )
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            gradient = model.p.grad
            row["gradient_to_next_step"] = gradient.detach().numpy().copy().tolist()
            row["finite"] = bool(finite and torch.isfinite(gradient).all())
        else:
            row["gradient_to_next_step"] = None
        history.append(row)
        emit("training_step", row)
        if not row["finite"]:
            raise ArithmeticError("nonfinite training value or gradient")
        if step < spec["steps"]:
            optimizer.step()
    final = model.p.detach().numpy().copy()
    change = bool(np.any(final[:4] != initial[:4]))
    all_finite = all(row["finite"] for row in history)
    descent = history[-1]["train_loss"] < history[0]["train_loss"]
    return {
        "history": history,
        "train_targets": train_truth.tolist(),
        "heldout_targets": heldout_truth.tolist(),
        "initial_train_loss": history[0]["train_loss"],
        "final_train_loss": history[-1]["train_loss"],
        "first_layer_parameter_difference": (final[:4] - initial[:4]).tolist(),
        "first_layer_actual_change": change,
        "all_finite": all_finite,
        "heldout_used_for_selection": False,
        "passed": bool(descent and change and all_finite),
    }


def now():
    return datetime.now(UTC).isoformat()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_ready(value):
    if isinstance(value, dict):
        return {key: json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, np.generic):
        return json_ready(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(json_ready(value), ensure_ascii=False, indent=2, allow_nan=False)
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    partial = args.output_dir / "partial.json"
    final = args.output_dir / "summary.json"
    manifest_path = HERE / "frozen_sources.json"
    doc = {
        "schema": "hepta.hcsn.coupled-boundary-bp.result.v1",
        "source_commit": args.source_commit,
        "started_utc": now(),
        "output_directory": str(args.output_dir.resolve()),
        "passed": False,
        "source_unchanged": False,
        "stages": [],
        "scientific_scope": "fixed finite operator composition",
        "runtime": {
            "python": sys.version,
            "bytecode_disabled": sys.dont_write_bytecode,
        },
    }
    source_names = []
    phase = "startup"
    save(partial, doc)

    def emit(name, record):
        nonlocal phase
        phase = name
        doc["stages"].append({"stage": name, "record": record})
        doc["active_stage"] = name
        save(partial, doc)
        print(json.dumps({"stage": len(doc["stages"]), "name": name}), flush=True)

    try:
        phase = "source_identity"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        doc["manifest_sha256_before"] = sha256(manifest_path)
        source_names = list(manifest["sources"])
        doc["sources_before"] = {name: sha256(ROOT / name) for name in source_names}
        if doc["sources_before"] != manifest["sources"]:
            raise RuntimeError("actual source hashes do not match the frozen manifest")
        if not sys.dont_write_bytecode:
            raise RuntimeError("run the frozen panel with Python -B")
        protocol = json.loads((HERE / "protocol_v1.json").read_text(encoding="utf-8"))
        doc["protocol"] = protocol
        doc["runtime"].update(
            {
                name: version(name)
                for name in ("numpy", "scipy", "torch", "threadpoolctl")
            }
        )
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        doc["runtime"]["torch_threads"] = torch.get_num_threads()
        save(partial, doc)
        with threadpool_limits(limits=1):
            model = CoupledBoundary(protocol)
            cases = []
            for feature in protocol["finite_difference"]["features"]:
                phase = f"feature_{feature}"
                case = feature_check(model, protocol, feature, emit)
                cases.append(case)
                emit("feature_summary", case)
            doc["feature_checks"] = cases
            controls = negative_controls(protocol, cases)
            doc["negative_controls"] = controls
            emit("negative_control_summary", controls)
            phase = "training"
            training = train_check(model, protocol, emit)
            doc["training"] = training
            emit("training_summary", training)
        comparisons = sum(
            len(row["stencils"]) * protocol["finite_difference"]["outputs"]
            for case in cases
            for row in case["finite_differences"]
        )
        doc["component_comparisons"] = comparisons
        doc["scientific_gates_passed"] = bool(
            comparisons == protocol["finite_difference"]["component_comparisons"]
            and all(case["passed"] for case in cases)
            and controls["passed"]
            and training["passed"]
        )
    except Exception as error:  # noqa: BLE001 - Retain every scientific/evidence failure.
        doc["failure"] = {
            "stage": phase,
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
        doc["scientific_gates_passed"] = False
    try:
        doc["manifest_sha256_after"] = sha256(manifest_path)
        doc["sources_after"] = {name: sha256(ROOT / name) for name in source_names}
        doc["source_unchanged"] = bool(
            source_names
            and doc.get("sources_before") == doc["sources_after"]
            and doc.get("manifest_sha256_before") == doc["manifest_sha256_after"]
        )
    except Exception as error:  # noqa: BLE001 - Preserve missing-source failure receipts.
        doc["source_after_error"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    doc["finished_utc"] = now()
    doc["passed"] = bool(
        doc.get("scientific_gates_passed")
        and doc["source_unchanged"]
        and "failure" not in doc
    )
    save(final, doc)
    print(json.dumps({"passed": doc["passed"], "summary": str(final)}), flush=True)
    return 0 if doc["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
