"""Complete fixed-population numerical qualification; never train or resample."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

import torch

from . import sampled_hepta_torch_logmass_v4 as new_kernel
from . import sampled_hepta_torch_v3 as old_kernel
from .logmass_qualification_plan_v1 import (
    NUMERICAL_TOLERANCES,
    ORIGINAL_TRACE_SHA256,
    PARAMETERS,
    PARENT_SOURCE_SHA256,
    SCHEMA,
    identity,
    population,
    protocol,
)
from .model import tensor_digest
from .temporal_fitting_contract_v1 import validate_runtime


TENSOR_FIELDS = (
    "voltage",
    "log_hit_mass",
    "hit",
    "unreset_endpoint",
    "conditional_bridge_probability",
    "transport_analytic_error",
    "transport_method",
    "hit_probability",
    "survival_probability",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def verify_source(path, pin):
    manifest, root = read(path), Path(path).resolve().parent
    require(sha(path) == pin, "New source manifest pin changed")
    entries = manifest["files"]
    for name, expected in entries.items():
        item = (root / name).resolve()
        require(
            item.is_relative_to(root) and item.is_file() and sha(item) == expected,
            "Scientific source member changed: " + name,
        )
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    require(actual == set(entries) | {Path(path).name}, "Unregistered source member")
    parent = root / "TEMPORAL_SOURCE_MANIFEST.json"
    require(sha(parent) == PARENT_SOURCE_SHA256, "Original temporal manifest changed")
    for name, expected in read(parent)["files"].items():
        require(
            sha(root / name) == expected, "Original inherited file changed: " + name
        )
    return root


def compare(value, reference, *, relative, absolute, label):
    expected = float(reference)
    require(
        math.isfinite(value) and math.isfinite(expected),
        "Nonfinite comparison: " + label,
    )
    if expected == 0.0:
        require(value == 0.0, "A zero reference changed: " + label)
        return {"absolute_difference": 0.0, "relative_difference": 0.0}
    difference = abs(value - expected)
    require(
        difference <= absolute + relative * abs(expected),
        "Numerical reference mismatch: " + label,
    )
    return {
        "absolute_difference": difference,
        "relative_difference": difference / abs(expected),
    }


def check_reference(sample, gradients, rows, reference):
    comparisons = []
    for index, row in enumerate(rows):
        known = reference[row["point_id"]]
        require(known["point"] == row, "Reference mathematical point differs")
        require(
            bool(sample.hit[index]) == known["expected_hit"],
            "Bridge event differs from fixed mathematical reference",
        )
        values = known["reference"]
        details = {}
        details["voltage"] = compare(
            float(sample.voltage[index]),
            values["voltage"],
            relative=NUMERICAL_TOLERANCES["voltage_relative"],
            absolute=NUMERICAL_TOLERANCES["voltage_absolute"],
            label=row["point_id"] + "/voltage",
        )
        for field, key in (
            ("hit_probability", "probability_hit"),
            ("survival_probability", "probability_survival"),
        ):
            details[field] = compare(
                float(getattr(sample, field)[index]),
                values[key],
                relative=NUMERICAL_TOLERANCES["positive_probabilities_relative"],
                absolute=0.0,
                label=row["point_id"] + "/" + field,
            )
        details["observed_log_mass"] = compare(
            float(sample.log_hit_mass[index]),
            values["log_mass"],
            relative=NUMERICAL_TOLERANCES["observed_log_mass_relative"],
            absolute=0.0,
            label=row["point_id"] + "/log_mass",
        )
        for group, group_gradients in gradients.items():
            for parameter, derivative in zip(PARAMETERS, group_gradients, strict=True):
                details[group + "/" + parameter] = compare(
                    float(derivative[index]),
                    values[group][parameter],
                    relative=NUMERICAL_TOLERANCES[group + "_relative"],
                    absolute=0.0,
                    label=row["point_id"] + "/" + group + "/" + parameter,
                )
        comparisons.append(
            {
                "point_id": row["point_id"],
                "comparisons": details,
                "event": bool(sample.hit[index]),
                "rounded_survival_is_one": bool(
                    sample.survival_probability[index] == 1
                ),
                "observed_log_mass": float(sample.log_hit_mass[index]),
            }
        )
    return comparisons


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.dont_write_bytecode, "Run -B / PYTHONDONTWRITEBYTECODE=1")
    root = Path(args.output).resolve()
    require(
        not root.is_relative_to(Path(args.source_manifest).resolve().parent),
        "Output must be outside source",
    )
    root.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    result = {
        "schema": SCHEMA + ".result",
        "status": "failed",
        "qualified": False,
        "kernel_api_attempts": 0,
        "successful_forward_returns": 0,
        "expected_rejections": 0,
        "autograd_calls": 0,
        "returned_gradient_tensor_arrays": 0,
        "optimizer_steps": 0,
        "neural_model_instantiations": 0,
        "random_draws": 0,
        "initial_weight_files": 0,
        "media_files": 0,
        "source_manifest_sha256": args.source_sha256,
        "calls": [],
        "ordinary_parity": [],
    }
    try:
        verify_source(args.source_manifest, args.source_sha256)
        torch.set_num_threads(1)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        environment = validate_runtime()
        inputs = Path(args.inputs)
        trace_path, reference_path = (
            inputs / "TERMS-004-EXCEPTION.json",
            inputs / "HIGH_PRECISION_REFERENCE.json",
        )
        require(
            sha(trace_path) == ORIGINAL_TRACE_SHA256, "Original exception input changed"
        )
        trace, references = read(trace_path), read(reference_path)
        declaration = protocol(trace, sha(reference_path))
        require(
            read(args.protocol) == declaration,
            "Protocol differs from executing fixed declaration",
        )
        cases = population(trace)
        require(
            references["population_sha256"] == identity(cases),
            "Reference population binding changed",
        )
        reference = {row["point"]["point_id"]: row for row in references["rows"]}
        expected_ids = [
            row["point_id"]
            for group in ("captured", "ordinary", "rare")
            for row in cases[group]
        ]
        require(
            len(reference) == len(references["rows"]) == 72
            and list(reference) == expected_ids,
            "Incomplete or reordered high-precision reference",
        )
        result.update(
            environment=environment,
            protocol_sha256=identity(declaration),
            protocol_file_sha256=sha(args.protocol),
            original_exception_trace_sha256=sha(trace_path),
            reference_sha256=sha(reference_path),
            population_sha256=identity(cases),
            inherited_original_source_members_unchanged=62,
            old_kernel_profile=old_kernel.PROFILE,
            new_kernel_profile=new_kernel.PROFILE,
        )
        write(
            root / "PLAN.json",
            {
                "protocol": declaration,
                "population": cases,
                "source_manifest_sha256": args.source_sha256,
                "environment": environment,
            },
        )
        global_rng_before = torch.random.get_rng_state().clone()
        successful = {}

        def execute(module, role, points, expected_error=None):
            index = result["kernel_api_attempts"]
            result["kernel_api_attempts"] += 1
            values = [
                torch.tensor(
                    [float.fromhex(row["input_binary64_hex"][name]) for row in points],
                    dtype=torch.float64,
                    requires_grad=True,
                )
                for name in PARAMETERS
            ]
            gaussian = torch.tensor(
                [float.fromhex(row["gaussian_binary64_hex"]) for row in points],
                dtype=torch.float64,
            )
            uniform = torch.tensor(
                [float.fromhex(row["uniform_binary64_hex"]) for row in points],
                dtype=torch.float64,
            )
            receipt = {
                "index": index,
                "role": role,
                "point_ids": [row["point_id"] for row in points],
                "case_id": identity([SCHEMA, role, points]),
                "expected_error": expected_error,
                "passed": False,
                "autograd_calls": 0,
            }
            prefix = f"CALL-{index:03d}-{role}"
            write(root / (prefix + "-STARTED.json"), receipt)
            sample, gradients = None, None
            try:
                try:
                    sample = module.sample_interval(
                        *values, gaussian=gaussian, uniform=uniform
                    )
                except BaseException as error:
                    receipt["exception"] = {
                        "type": type(error).__name__,
                        "message": str(error),
                        "traceback": traceback.format_exc(),
                    }
                    require(
                        expected_error == [type(error).__name__, str(error)],
                        "Unexpected kernel rejection",
                    )
                    result["expected_rejections"] += 1
                    receipt["passed"] = True
                if sample is not None:
                    result["successful_forward_returns"] += 1
                    forward_payload = {
                        "schema": SCHEMA + ".raw-forward-witness",
                        "receipt_identity": receipt["case_id"],
                        "points": points,
                        "module_profile": module.PROFILE,
                        "inputs": {
                            name: value.detach().clone()
                            for name, value in zip(PARAMETERS, values, strict=True)
                        },
                        "gaussian": gaussian,
                        "uniform": uniform,
                        "outputs": {
                            name: getattr(sample, name).detach().clone()
                            for name in TENSOR_FIELDS
                        },
                    }
                    forward_path = root / (prefix + "-FORWARD.pt")
                    torch.save(forward_payload, forward_path)
                    receipt["raw_forward"] = {
                        "path": forward_path.name,
                        "sha256": sha(forward_path),
                        "bytes": forward_path.stat().st_size,
                        "payload_sha256": tensor_digest(forward_payload),
                    }
                    require(
                        expected_error is None,
                        "An unsupported/old-rare case unexpectedly returned",
                    )
                    for name in TENSOR_FIELDS:
                        require(
                            bool(torch.isfinite(getattr(sample, name)).all()),
                            "Nonfinite returned tensor: " + name,
                        )
                    gradients = {}
                    for target, objective in (
                        ("transport", sample.voltage.sum()),
                        ("score", sample.log_hit_mass.sum()),
                    ):
                        result["autograd_calls"] += 1
                        receipt["autograd_calls"] += 1
                        grad = torch.autograd.grad(
                            objective,
                            values,
                            retain_graph=target == "transport",
                            allow_unused=False,
                        )
                        result["returned_gradient_tensor_arrays"] += len(grad)
                        gradients[target] = tuple(
                            value.detach().clone() for value in grad
                        )
                        gradient_path = root / (prefix + "-" + target + "-GRADIENT.pt")
                        torch.save(
                            {"parameters": PARAMETERS, "gradients": gradients[target]},
                            gradient_path,
                        )
                        receipt.setdefault("raw_gradient_blocks", {})[target] = {
                            "path": gradient_path.name,
                            "sha256": sha(gradient_path),
                            "bytes": gradient_path.stat().st_size,
                        }
                        require(
                            len(grad) == 6
                            and all(
                                bool(torch.isfinite(value).all()) for value in grad
                            ),
                            "Incomplete/nonfinite input gradients",
                        )
                    payload = {
                        "schema": SCHEMA + ".raw-kernel-witness",
                        "receipt_identity": receipt["case_id"],
                        "points": points,
                        "module_profile": module.PROFILE,
                        "inputs": {
                            name: value.detach().clone()
                            for name, value in zip(PARAMETERS, values, strict=True)
                        },
                        "gaussian": gaussian,
                        "uniform": uniform,
                        "outputs": {
                            name: getattr(sample, name).detach().clone()
                            for name in TENSOR_FIELDS
                        },
                        "gradients": gradients,
                    }
                    raw_path = root / (prefix + ".pt")
                    torch.save(payload, raw_path)
                    require(
                        tensor_digest(
                            torch.load(raw_path, weights_only=True, map_location="cpu")
                        )
                        == tensor_digest(payload),
                        "Raw numerical witness changed on strict load",
                    )
                    receipt["raw_witness"] = {
                        "path": raw_path.name,
                        "sha256": sha(raw_path),
                        "bytes": raw_path.stat().st_size,
                        "payload_sha256": tensor_digest(payload),
                    }
                    receipt["reference_checks"] = check_reference(
                        sample, gradients, points, reference
                    )
                    receipt["passed"] = True
                    successful[(role, tuple(receipt["point_ids"]))] = payload
            except BaseException as error:
                receipt["qualification_failure"] = {
                    "type": type(error).__name__,
                    "message": str(error),
                    "traceback": traceback.format_exc(),
                }
            write(root / (prefix + "-RESULT.json"), receipt)
            result["calls"].append(receipt)

        execute(new_kernel, "new", cases["captured"])
        for row in cases["ordinary"]:
            execute(old_kernel, "old", [row])
            execute(new_kernel, "new", [row])
            old = successful.get(("old", (row["point_id"],)))
            new = successful.get(("new", (row["point_id"],)))
            equal = old is not None and new is not None
            details = {}
            if equal:
                details = {
                    name: tensor_digest(old["outputs"][name])
                    == tensor_digest(new["outputs"][name])
                    for name in TENSOR_FIELDS
                }
                details.update(
                    {
                        group + "/" + name: tensor_digest(left) == tensor_digest(right)
                        for group in ("transport", "score")
                        for name, left, right in zip(
                            PARAMETERS,
                            old["gradients"][group],
                            new["gradients"][group],
                            strict=True,
                        )
                    }
                )
                equal = all(details.values())
            result["ordinary_parity"].append(
                {
                    "point_id": row["point_id"],
                    "all_tensor_and_gradient_bytes_equal": equal,
                    "field_equalities": details,
                }
            )
        old_rejection = [
            "FloatingPointError",
            "First-passage probabilities outside strict numerical interior",
        ]
        for row in cases["rare"]:
            execute(old_kernel, "old", [row], old_rejection)
            execute(new_kernel, "new", [row])
        for row in cases["unsupported"]:
            execute(new_kernel, "new", [row], row["expected_error"])
        result["global_rng_unchanged"] = torch.equal(
            global_rng_before, torch.random.get_rng_state()
        )
        verify_source(args.source_manifest, args.source_sha256)
        result["actual_population_complete"] = (
            result["kernel_api_attempts"] == declaration["kernel_forward_calls"]
            and result["successful_forward_returns"]
            == declaration["successful_forward_returns"]
            and result["expected_rejections"] == declaration["expected_rejections"]
            and result["autograd_calls"] == declaration["autograd_calls"]
            and result["returned_gradient_tensor_arrays"]
            == declaration["returned_gradient_tensor_arrays"]
        )
        result["qualified"] = (
            result["actual_population_complete"]
            and result["global_rng_unchanged"]
            and len(result["calls"]) == 89
            and all(row["passed"] for row in result["calls"])
            and len(result["ordinary_parity"]) == 16
            and all(
                row["all_tensor_and_gradient_bytes_equal"]
                for row in result["ordinary_parity"]
            )
        )
        result["status"] = (
            "qualified_numerical_profile"
            if result["qualified"]
            else "failed_complete_qualification"
        )
    except BaseException as error:
        result["exception"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    finally:
        result["wall_seconds"] = time.perf_counter() - started
        result["cpu_seconds"] = time.process_time() - cpu
        result["not_temporal_training_qualification"] = True
        result["not_full_real_law_or_roundoff_certificate"] = True
        write(root / "RESULTS.json", result)
    return 0 if result["qualified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
