"""File, runtime and complete-population contracts for the new temporal study."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import platform
import re
import sys

import numpy as np
import PIL
import torch

from .proper_fitting_worker_v4 import sha, write_json
from .temporal_fitting_plan_v2 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    BASE_NUMERICAL_SOURCE_SHA256,
    INHERITED_SOURCE_SHA256,
    KERNEL_PROTOCOL_FILE_SHA256,
    KERNEL_PROTOCOL_SHA256,
    NUMERICAL_KERNEL_SHA256,
    RUN_ID_PREFIX,
    SCHEMA,
    identity,
    protocol,
    run_id,
    specification,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_sha(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def read_pinned(path, pin):
    require(valid_sha(pin) and sha(path) == pin, "Pinned JSON bytes changed")
    return json.loads(Path(path).read_bytes())


def relative_file(root, name):
    require(type(name) is str and name != "", "Empty relative artifact path")
    p = PurePosixPath(name)
    require(
        not p.is_absolute() and ".." not in p.parts and str(p) == name,
        "Artifact path is not normalized and relative",
    )
    path = Path(root) / name
    require(
        path.is_file() and not path.is_symlink(), "Artifact is missing or a symlink"
    )
    require(
        path.resolve().is_relative_to(Path(root).resolve()),
        "Artifact escapes its declared root",
    )
    return path


def seal_inventory(root, receipt_name):
    root = Path(root)
    require(
        not (root / "ALL_FILES.json").exists() and not (root / receipt_name).exists(),
        "A complete receipt/inventory cannot be overwritten",
    )
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Symlinked scientific artifacts are unsupported")
        if path.is_file():
            name = path.relative_to(root).as_posix()
            files[name] = {"sha256": sha(path), "bytes": path.stat().st_size}
    write_json(
        root / "ALL_FILES.json",
        {
            "schema": SCHEMA + ".all-files",
            "files": files,
            "excluded_terminal_receipt": receipt_name,
            "all_complete_before_receipt": True,
        },
    )
    return sha(root / "ALL_FILES.json")


def verify_inventory(root, receipt_name, receipt_pin):
    root = Path(root)
    receipt = read_pinned(relative_file(root, receipt_name), receipt_pin)
    inventory = read_pinned(
        relative_file(root, "ALL_FILES.json"), receipt["all_files_sha256"]
    )
    require(
        inventory.get("schema") == SCHEMA + ".all-files"
        and inventory.get("excluded_terminal_receipt") == receipt_name
        and inventory.get("all_complete_before_receipt") is True,
        "Inventory is not the terminal receipt's complete scientific tree",
    )
    expected = set(inventory["files"]) | {"ALL_FILES.json", receipt_name}
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(expected == actual, "Scientific tree has missing, extra or unsealed files")
    for name, item in inventory["files"].items():
        path = relative_file(root, name)
        require(
            set(item) == {"bytes", "sha256"}
            and type(item["bytes"]) is int
            and path.stat().st_size == item["bytes"]
            and valid_sha(item["sha256"])
            and sha(path) == item["sha256"],
            "Scientific artifact bytes changed: " + name,
        )
    return receipt, inventory


def runtime_identity():
    return {
        "python": str(platform.python_version()),
        "python_implementation": str(platform.python_implementation()),
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "pillow": str(PIL.__version__),
        "platform": str(platform.platform()),
        "machine": str(platform.machine()),
        "byteorder": str(sys.byteorder),
        "device": "cpu",
        "model_precision": "float64",
        "default_dtype": str(torch.get_default_dtype()),
        "default_device": str(torch.get_default_device()),
        "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "matmul_precision": str(torch.get_float32_matmul_precision()),
        "cpu_capability": str(torch.backends.cpu.get_cpu_capability()),
        "torch_build_sha256": hashlib.sha256(
            torch.__config__.show().encode()
        ).hexdigest(),
    }


def validate_runtime():
    actual = runtime_identity()
    require(
        actual["device"] == "cpu"
        and actual["model_precision"] == "float64"
        and actual["default_dtype"] == "torch.float32"
        and actual["default_device"] == "cpu"
        and actual["torch_threads"] == actual["torch_interop_threads"] == 1
        and actual["deterministic_algorithms"] is True,
        "Execution differs from the registered CPU numerical profile",
    )
    return actual


def verify_protocol(path):
    value = json.loads(Path(path).read_bytes())
    require(value == protocol(), "Protocol file differs from the executing frozen plan")
    return {"protocol_sha256": identity(value), "protocol_file_sha256": sha(path)}


def verify_inheritance(source_root):
    root = Path(source_root)
    old = root / "LOGMASS_SOURCE_MANIFEST.json"
    require(
        sha(old) == BASE_NUMERICAL_SOURCE_SHA256,
        "The complete numerical-kernel parent manifest changed",
    )
    inherited = json.loads(old.read_bytes())
    package = "experiments/multimodal_output_portfolio/joint_hepta_20261029/"
    forked = {
        package + "sampled_hepta_core_v3.py": "sampled_hepta_core_v3.py",
        package
        + "sampled_execution_contract_v3.py": "sampled_execution_contract_v3.py",
    }
    actual_forks = {}
    require(len(inherited["files"]) == 65, "Wrong complete numerical parent population")
    for name, expected in inherited["files"].items():
        path = relative_file(root, name)
        if name in forked:
            baseline = relative_file(root, "provenance/parent_2b2be/" + forked[name])
            require(
                sha(baseline) == expected and sha(path) != expected,
                "The explicit numerical wiring fork lost its original bytes",
            )
            actual_forks[name] = {
                "parent_sha256": expected,
                "current_sha256": sha(path),
                "parent_original_path": str(baseline.relative_to(root)),
            }
        else:
            require(
                sha(path) == expected, "An undeclared inherited file changed: " + name
            )
    require(
        sha(root / "SOURCE_MANIFEST.json") == INHERITED_SOURCE_SHA256,
        "Original proper-fitting manifest changed",
    )
    require(
        sha(root / package / "sampled_hepta_torch_logmass_v4.py")
        == NUMERICAL_KERNEL_SHA256,
        "The qualified small-hit kernel changed",
    )
    return {
        "manifest_sha256": BASE_NUMERICAL_SOURCE_SHA256,
        "declared_files": len(inherited["files"]),
        "parent_total_members": 66,
        "byteexact_parent_members": 64,
        "byteexact_original_temporal_members": 60,
        "explicit_wiring_forks": actual_forks,
        "all_three_original_parent_manifests_byteexact": True,
    }


def verify_kernel_inputs(inputs):
    from .logmass_qualification_plan_v1 import (
        HIGH_PRECISION_REFERENCE_SHA256,
        ORIGINAL_TRACE_SHA256,
    )

    root = Path(inputs)
    for name, expected in {
        "TERMS-004-EXCEPTION.json": ORIGINAL_TRACE_SHA256,
        "HIGH_PRECISION_REFERENCE.json": HIGH_PRECISION_REFERENCE_SHA256,
        "KERNEL_PROTOCOL.json": KERNEL_PROTOCOL_FILE_SHA256,
    }.items():
        require(
            sha(relative_file(root, name)) == expected,
            "The fixed kernel qualification input changed: " + name,
        )
    require(
        identity(json.loads((root / "KERNEL_PROTOCOL.json").read_bytes()))
        == KERNEL_PROTOCOL_SHA256,
        "Kernel protocol canonical identity changed",
    )


def collect_kernel_qualification(reference, inputs, source_sha, environment):
    from .logmass_qualification_plan_v1 import SCHEMA as KERNEL_SCHEMA, population

    directory = Path(reference["directory"])
    result, _ = verify_inventory(directory, "RESULTS.json", reference["result_sha256"])
    require(
        result.get("schema") == KERNEL_SCHEMA + ".result"
        and result.get("qualified") is True
        and result.get("status") == "qualified_numerical_profile"
        and result.get("actual_population_complete") is True
        and result.get("global_rng_unchanged") is True
        and result.get("source_manifest_sha256") == source_sha
        and result.get("protocol_sha256") == KERNEL_PROTOCOL_SHA256
        and result.get("protocol_file_sha256") == KERNEL_PROTOCOL_FILE_SHA256
        and result.get("environment") == environment
        and result.get("inherited_original_source_members_unchanged") == 60
        and result.get("parent_numerical_source_members_unchanged") == 64
        and result.get("explicit_temporal_v2_wiring_forks") == 2,
        "The complete same-source/runtime numerical kernel qualification is missing",
    )
    counts = {
        "kernel_api_attempts": 89,
        "successful_forward_returns": 57,
        "expected_rejections": 32,
        "autograd_calls": 114,
        "returned_gradient_tensor_arrays": 684,
        "optimizer_steps": 0,
        "neural_model_instantiations": 0,
        "random_draws": 0,
        "initial_weight_files": 0,
        "media_files": 0,
    }
    require(
        all(result.get(key) == value for key, value in counts.items()),
        "The numerical qualification denominators changed",
    )
    trace = json.loads((Path(inputs) / "TERMS-004-EXCEPTION.json").read_bytes())
    cases = population(trace)
    expected = [("new", cases["captured"])]
    for group in ("ordinary", "rare"):
        for point in cases[group]:
            expected.extend((("old", [point]), ("new", [point])))
    expected.extend(("new", [point]) for point in cases["unsupported"])
    require(
        len(result["calls"]) == len(expected) == 89,
        "Numerical qualification case population is incomplete",
    )
    for index, (call, (role, points)) in enumerate(
        zip(result["calls"], expected, strict=True)
    ):
        require(
            call.get("index") == index
            and call.get("role") == role
            and call.get("point_ids") == [point["point_id"] for point in points]
            and call.get("case_id") == identity([KERNEL_SCHEMA, role, points])
            and call.get("passed") is True,
            "A numerical qualification point is missing, duplicated, reordered or failed",
        )
        for key in ("raw_forward", "raw_witness"):
            if key in call:
                raw = call[key]
                path = relative_file(directory, raw["path"])
                require(
                    sha(path) == raw["sha256"] and path.stat().st_size == raw["bytes"],
                    "Numerical raw forward or gradient witness changed",
                )
        for raw in call.get("raw_gradient_blocks", {}).values():
            path = relative_file(directory, raw["path"])
            require(
                sha(path) == raw["sha256"] and path.stat().st_size == raw["bytes"],
                "Numerical raw gradient block changed",
            )
    parity = result["ordinary_parity"]
    require(len(parity) == 16, "Ordinary byte-equivalence population changed")
    for row, point in zip(parity, cases["ordinary"], strict=True):
        require(
            row["point_id"] == point["point_id"]
            and row["all_tensor_and_gradient_bytes_equal"] is True
            and len(row["field_equalities"]) == 21
            and all(value is True for value in row["field_equalities"].values()),
            "Ordinary output or gradient byte equivalence failed",
        )
    return {
        "result_sha256": reference["result_sha256"],
        "all_files_sha256": result["all_files_sha256"],
        "source_manifest_sha256": source_sha,
        "protocol_sha256": KERNEL_PROTOCOL_SHA256,
        "protocol_file_sha256": KERNEL_PROTOCOL_FILE_SHA256,
        "runtime_payload_sha256": identity(environment),
        "kernel_module_sha256": NUMERICAL_KERNEL_SHA256,
        "qualified": True,
        "ordinary_byte_pairs_complete": 16,
        **counts,
    }


def require_kernel_qualification_summary(qualification, source_sha, environment):
    summary = qualification.get("kernel_numerical_qualification", {})
    require(
        summary.get("qualified") is True
        and summary.get("source_manifest_sha256") == source_sha
        and summary.get("protocol_sha256") == KERNEL_PROTOCOL_SHA256
        and summary.get("protocol_file_sha256") == KERNEL_PROTOCOL_FILE_SHA256
        and summary.get("runtime_payload_sha256") == identity(environment)
        and summary.get("kernel_module_sha256") == NUMERICAL_KERNEL_SHA256
        and summary.get("kernel_api_attempts") == 89
        and summary.get("successful_forward_returns") == 57
        and summary.get("expected_rejections") == 32
        and summary.get("autograd_calls") == 114
        and summary.get("returned_gradient_tensor_arrays") == 684
        and summary.get("ordinary_byte_pairs_complete") == 16
        and all(
            summary.get(key) == 0
            for key in (
                "optimizer_steps",
                "neural_model_instantiations",
                "random_draws",
                "initial_weight_files",
                "media_files",
            )
        )
        and valid_sha(summary.get("result_sha256"))
        and valid_sha(summary.get("all_files_sha256")),
        "The pinned six-block qualification lacks its numerical kernel gate",
    )


def training_binding(
    source_sha,
    protocol_pins,
    qualification_sha,
    ancestor,
    condition,
    replicate,
    *,
    qualification=False,
):
    require(
        valid_sha(source_sha)
        and set(protocol_pins) == {"protocol_sha256", "protocol_file_sha256"}
        and all(valid_sha(pin) for pin in protocol_pins.values()),
        "Invalid source/protocol bindings",
    )
    require(ancestor in dict(ANCESTORS), "Unknown ancestor binding")
    require(
        (qualification and qualification_sha is None)
        or (not qualification and valid_sha(qualification_sha)),
        "Formal training requires the pinned complete new qualification",
    )
    from .temporal_fitting_plan_v2 import QUALIFICATION_REPLICATE

    if qualification:
        require(
            condition in ("H1-U24", "H3-U24") and replicate == QUALIFICATION_REPLICATE,
            "Qualification cohort identity changed",
        )
        label, total = (
            RUN_ID_PREFIX + ancestor + "--qualification--" + condition.lower(),
            1,
        )
    else:
        label, total = (
            run_id(ancestor, condition, replicate),
            specification(condition)["updates"],
        )
    environment = validate_runtime()
    return {
        "schema": SCHEMA + ".training-binding",
        "source_manifest_sha256": source_sha,
        **protocol_pins,
        "qualification_sha256": qualification_sha,
        "role": "QUALIFICATION_TRAIN" if qualification else "TRAIN",
        "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "ancestor": ancestor,
        "ancestor_file_sha256": dict(ANCESTORS)[ancestor],
        "condition": condition,
        "replicate": replicate,
        "run_id": label,
        "total_updates": total,
        "environment": environment,
        "runtime_payload_sha256": identity(environment),
    }
