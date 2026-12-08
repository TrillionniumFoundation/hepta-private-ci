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
from .temporal_fitting_plan_v1 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    EXPECTED_RUNTIME,
    EXPECTED_RUNTIME_SHA256,
    INHERITED_SOURCE_SHA256,
    LOGMASS_KERNEL_SHA256,
    PARENT_TEMPORAL_SOURCE_SHA256,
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
    require(
        actual == EXPECTED_RUNTIME and identity(actual) == EXPECTED_RUNTIME_SHA256,
        "Execution differs from the prequalified 18-field ai395 v3 environment",
    )
    return actual


def verify_protocol(path):
    value = json.loads(Path(path).read_bytes())
    require(value == protocol(), "Protocol file differs from the executing frozen plan")
    return {"protocol_sha256": identity(value), "protocol_file_sha256": sha(path)}


def verify_inheritance(source_root):
    """Check the complete frozen Kaggle parent and only two declared amendments."""
    root = Path(source_root)
    parent_pin = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
    parent_path = relative_file(root, "TEMPORAL_SOURCE_MANIFEST_V2.json")
    parent = read_pinned(parent_path, parent_pin)
    overlay = json.loads(
        relative_file(root, "ENVIRONMENT_OVERLAY_V3.json").read_bytes()
    )
    prefix = "experiments/multimodal_output_portfolio/joint_hepta_20261029/"
    amended = {
        prefix + name
        for name in ("temporal_fitting_plan_v1.py", "temporal_fitting_contract_v1.py")
    }
    require(
        overlay.get("schema") == SCHEMA + ".environment-overlay"
        and overlay.get("parent_v2_source_manifest_sha256") == parent_pin
        and set(overlay.get("modified_files", {})) == amended,
        "The ai395 environment overlay changed its declared scope",
    )
    for name, expected in parent["files"].items():
        path = relative_file(root, name)
        if name in amended:
            row = overlay["modified_files"][name]
            require(
                set(row) == {"before_sha256", "after_sha256"}
                and row["before_sha256"] == expected
                and valid_sha(row["after_sha256"])
                and sha(path) == row["after_sha256"],
                "An explicitly amended environment file changed: " + name,
            )
        else:
            require(
                sha(path) == expected,
                "An unchanged Kaggle-parent file changed: " + name,
            )
    old = relative_file(root, "SOURCE_MANIFEST.json")
    original_temporal = relative_file(root, "TEMPORAL_SOURCE_MANIFEST.json")
    require(
        sha(old) == INHERITED_SOURCE_SHA256
        and sha(original_temporal) == PARENT_TEMPORAL_SOURCE_SHA256
        and sha(relative_file(root, prefix + "sampled_hepta_torch_logmass_v4.py"))
        == LOGMASS_KERNEL_SHA256,
        "Original source provenance or numerical kernel changed",
    )
    return {
        "manifest_sha256": INHERITED_SOURCE_SHA256,
        "declared_files": len(json.loads(old.read_bytes())["files"]),
        "original_manifest_also_byteexact": True,
        "parent_temporal_source_sha256": PARENT_TEMPORAL_SOURCE_SHA256,
        "parent_temporal_manifest_also_byteexact": True,
        "parent_v2_source_manifest_sha256": parent_pin,
        "parent_v2_manifest_also_byteexact": True,
        "parent_v2_members_verified": len(parent["files"]),
        "original_source_files_all_byteexact": False,
        "explicitly_amended_files": sorted(amended),
        "overlay_file_sha256": sha(root / "ENVIRONMENT_OVERLAY_V3.json"),
        "all_unamended_v2_members_byteexact": True,
        "no_old_endpoint_or_qualification_reuse": True,
        "no_old_endpoint_reuse": True,
    }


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
    from .temporal_fitting_plan_v1 import QUALIFICATION_REPLICATE

    if qualification:
        require(
            condition in ("H1-U24", "H3-U24") and replicate == QUALIFICATION_REPLICATE,
            "Qualification cohort identity changed",
        )
        label, total = ancestor + "--qualification--" + condition.lower(), 1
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
