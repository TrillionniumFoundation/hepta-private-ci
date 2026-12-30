"""Bind the original application ABI and versioned public caller to global CI."""
import json
from pathlib import Path

import qualification_custody as custody

ABI_STAGE = "patch_application-abi"
CALLER_STAGE = "patch-application-public-v2"


def historical_inputs(repo):
    """Declare the complete published crate and unchanged v1/observer provenance."""
    selection = Path(repo) / "hia/toolchain.json"
    if not selection.is_file() or "patch_application" not in json.loads(selection.read_bytes()).get("modules", []):
        return []
    path = Path(repo) / "hia/tests/fixtures/patch_application_v2_originals.json"
    custody.require(custody.sha(path) == "851c63b58eda2bba1ef6231a8e874322aa68fb39b90bee8dc84957dcc4ca6daf",
                    "application published source inventory differs")
    value = json.loads(path.read_bytes())
    custody.require(value["schema"] == "codex.hia.patch-application-ci-originals.v1"
                    and len(value["files"]) == 105
                    and len({(row["revision"], row["path"]) for row in value["files"]}) == 105,
                    "application complete historical source scope differs")
    return value["files"]


def admit_abi(repo, native, path, *, source_root=None, native_root=None, record=None):
    repo, native, path = Path(repo), Path(native), Path(path)
    source_root = Path(source_root or repo)
    native_root = Path(native_root or native)
    value = json.loads(path.read_bytes())
    expected = {
        "schema": "codex.hia.patch-application-abi.v1", "passed": True,
        "native_calls": 2790, "error_no_write_cases": 1841, "legal_transitions": 25,
        "concurrent_calls": 512, "unaligned_disjoint_buffers": True, "skipped": 0,
        "source_and_artifacts_unchanged": True, "public_original_qualified": False,
        "cargo_qualified": False, "whole_product_qualified": False,
        "legacy_retirement_qualified": False,
    }
    custody.require(all(type(value.get(key)) is type(item) and value[key] == item
                        for key, item in expected.items()),
                    "application raw ABI population or scope differs")
    build_path = native / "build.json"
    build = json.loads(build_path.read_bytes())
    lock = json.loads((repo / "hia/toolchain.json").read_bytes())
    custody.require(value.get("build_report_sha256") == custody.sha(build_path)
                    and value.get("compiler_sha256") == build["compiler_sha256"] == lock["bootstrap_sha256"]
                    and build.get("toolchain") == lock and build.get("status") == "built"
                    and build.get("compiler_fixed_point") is True
                    and set(build["modules"]) == set(lock["modules"]),
                    "application raw ABI belongs to another current build")
    source_names = (
        "hia/tests/test_patch_application_abi.py", "hia/patch_application.hepta",
        "hia/patch_application_buffer_contract.json", "hia/toolchain.json",
        "hia/build.py", "hia/cargo_build.rs",
    )
    native_names = (
        "build.json", "patch_application.o", "patch_application.input.bin",
        "patch_application.namespaced.o", "libcodex_hia_patch_application.a",
        "libcodex_hia_patch_application.so", "bootstrap/B1.image.bin",
        "bootstrap/B2.image.bin", "bootstrap/B3.image.bin",
    )
    required = {str(source_root / name) for name in source_names}
    required.update(str(native_root / name) for name in native_names)
    inputs = value.get("inputs", {})
    custody.require(isinstance(inputs, dict) and required <= inputs.keys(),
                    "application raw ABI omitted source, compiler or native inputs")
    for name, expected_input in inputs.items():
        original = Path(name)
        custody.require(original.is_absolute() and ".." not in original.parts,
                        "application raw ABI input is not canonical")
        if original.is_relative_to(source_root):
            actual = repo / original.relative_to(source_root)
        else:
            custody.require(original.is_relative_to(native_root),
                            "application raw ABI input escaped source/native custody")
            actual = native / original.relative_to(native_root)
        current = custody.identity(actual)
        custody.require({key: current[key] for key in ("bytes", "sha256")} == expected_input,
                        "application raw ABI input bytes changed")
        if record is not None:
            record(actual, current["sha256"])
    report = record(path) if record is not None else custody.identity(path)
    return {"report": str(path), "sha256": report["sha256"], "report_identity": report,
            "native_calls": value["native_calls"], "current_modules": len(lock["modules"])}
