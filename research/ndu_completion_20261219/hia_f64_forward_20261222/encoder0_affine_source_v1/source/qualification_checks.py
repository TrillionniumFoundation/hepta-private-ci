"""Checks for the existing NativeBuild and byte-runner receipts."""
import json
import os
from pathlib import Path
import shutil
import sys
from qualification_io import digest

COMPILER_COMMIT = "d3e2c90173cf733e42b299d0c4274df4b593a12f"
COMPILER_TREE = "8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49"
COMPILER_PINS = {
    "tools/qualify_hia_selfhost.py": (63776, "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"),
    "tools/hia_selfhost_child.py": (6791, "1d298396e97b6d362bcd51121eff1d2f411305133fadb1c974477b2dd9052c29"),
    "hepta/hia_agent_assembly.py": (15216, "e37095496bf159ad573a31214d4d73e916648b4f0664edb541014f54681fbc03"),
    "hepta/hia_program_native.py": (52188, "84f0ac31384218c0e9f3f0adb41f5551ce3aa6cf84ebec3a5eb70416a021d81a"),
}


def runtime(book, selection):
    if selection.get("schema") != "ndu.encoder0.affine.runtime-selection.v1":
        raise ValueError("runtime_selection_schema")
    if selection.get("compiler_commit") != COMPILER_COMMIT or selection.get("compiler_tree") != COMPILER_TREE:
        raise ValueError("compiler_selection_identity")
    compiler = Path(selection["hepta_root"])
    if not compiler.is_absolute() or compiler.resolve(strict=True) != compiler:
        raise ValueError("compiler_canonical_root")
    if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
        raise ValueError("isolated_python_required")
    for name in ("python", "git", "ld"):
        item = selection[name]
        if type(item["bytes"]) is not int or type(item["sha256"]) is not str:
            raise ValueError("runtime_identity_types")
        resolved = Path(sys.executable).resolve(strict=True) if name == "python" else Path(shutil.which(name) or "").resolve(strict=True)
        if str(resolved) != item["path"]:
            raise ValueError("selected_executable:" + name)
        book.read(item["path"], item["bytes"], item["sha256"])
    if selection["python_version"] != sys.version:
        raise ValueError("python_version_identity")
    for relative, (size, sha) in COMPILER_PINS.items():
        book.read(compiler / relative, size, sha)
    return compiler


def image_from_manifest(path, module_source_sha):
    path = Path(path)
    manifest_raw = path.read_bytes()
    if len(manifest_raw) > 65536:
        raise ValueError("native_manifest_bound")
    value = json.loads(manifest_raw)
    required = {"schema": "hepta.runtime.native-module.v1",
                "abi": "hepta.runtime.borrowed-bytes.linux-x86_64.v1",
                "target": "linux-x86_64", "compiler_commit": COMPILER_COMMIT,
                "source_sha256": module_source_sha,
                "qualification": "development_fixed_point", "standalone": None}
    if any(value.get(k) != v for k, v in required.items()):
        raise ValueError("native_manifest_scope")
    if value.get("compiler_sha256") != "bfd603dd2b40974d2083b567b4295fb3975938da8435dd636514fc197c485de0":
        raise ValueError("native_compiler_generation")
    name = value["image"]
    if type(name) is not str or Path(name).name != name:
        raise ValueError("native_image_name")
    image = path.parent / name
    raw = image.read_bytes()
    if not 0 < len(raw) <= 1 << 20 or digest(raw) != value["image_sha256"]:
        raise ValueError("native_image_bytes")
    return image, {"path": str(image), "bytes": len(raw), "sha256": digest(raw),
                   "manifest_bytes": len(manifest_raw), "manifest_sha256": digest(manifest_raw)}


def check_case(case, receipt, output, image, runner_sha):
    expected = case["expected_output"]
    checks = {
        "returned": receipt.get("status") == "returned",
        "abi_zero": type(receipt.get("abi_status")) is int and receipt["abi_status"] == 0,
        "core_return": type(receipt.get("core_u32")) is int and receipt["core_u32"] == case["expected_return"],
        "unpacked_return": type(receipt.get("result_u64")) is int and receipt["result_u64"] == case["expected_return"],
        "source_unchanged": receipt.get("source_unchanged") is True,
        "source_identity": receipt.get("source_sha256") == digest(case["source"]) == receipt.get("input_sha256"),
        "input_extent": type(receipt.get("input_bytes")) is int and receipt["input_bytes"] == len(case["source"]),
        "image_identity": receipt.get("artifact_sha256") == image["sha256"] == receipt.get("image_sha256"),
        "runner_identity": receipt.get("runner_sha256") == runner_sha,
        "fixed_format": receipt.get("format") == "flat-x86-64",
        "no_compiler_in_native_child": receipt.get("forbidden_compiler_modules_loaded") == [],
        "complete_output": type(output) is bytes and len(output) == case["capacity"],
        "output_identity": receipt.get("output_sha256") == digest(output),
        "output_exact": output == expected,
        "native_elapsed_observed": type(receipt.get("native_elapsed_ns")) is int and receipt["native_elapsed_ns"] >= 0,
        "child_cpu_cap": receipt.get("limits", {}).get("cpu_seconds") == 10,
        "child_address_cap": receipt.get("limits", {}).get("address_bytes") == 256 << 20,
        "workspace_extent": receipt.get("limits", {}).get("workspace_bytes") == case["workspace_size"],
    }
    counters = receipt.get("workspace_header", {})
    if case["expected_counters"] is None:
        checks["workspace_counters"] = counters == {}
    else:
        checks["workspace_counters"] = all(
            type(counters.get(str(8 * i))) is int and counters[str(8 * i)] == expected
            for i, expected in enumerate(case["expected_counters"]))
    if case["scope"] in ("literal", "modified_bytes_refusal") and case["expected_return"] != 8:
        checks["rejection_output_unchanged"] = receipt.get("output_unchanged") is True
    return checks


def public_case(case):
    return {k: v for k, v in case.items() if k not in ("source", "expected_output")} | {
        "input_bytes": len(case["source"]), "input_sha256": digest(case["source"]),
        "expected_output_hex": case["expected_output"].hex(),
        "expected_output_sha256": digest(case["expected_output"])}


def loaded_sources(compiler, checkpoint):
    result = {}
    for name, module in tuple(sys.modules.items()):
        checkpoint()
        if name == "hepta" or name.startswith("hepta.") or name == "tools" or name.startswith("tools."):
            location = getattr(module, "__file__", None)
            if not location:
                continue
            path = Path(location).resolve(strict=True)
            if not path.is_relative_to(compiler):
                raise ValueError("compiler_module_origin:" + name)
            result[str(path)] = digest(path.read_bytes())
    return result
