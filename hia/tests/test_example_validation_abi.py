#!/usr/bin/env python3
"""Qualify complete example validation with six real Rust owner configurations.

Original/current-default/current-native each execute checked and optimized.
Whole crate tests, Core consumers and pre-existing raw gates remain separate.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time

from example_validation_common import ROOT, command, identity, recheck, track
from example_validation_oracle import (
    FIXTURE, ORIGINAL_MANIFEST_SHA256, ORIGINAL_REVISION, ORIGINAL_TREE, NATIVE_MODULES,
    capture_dependencies, compile_and_execute, default_projection, originals,
)
from example_validation_workspace import admit_original_workspace, recheck_original_workspace
from test_network_host_abi import native_inputs

HERE = Path(__file__).resolve().parent
NEW_SOURCE_PATHS = (
    "codex-rs/execpolicy/src/hia_native_example_validation.rs",
    "codex-rs/execpolicy/src/hia_native_example_validation_wire.rs",
    "codex-rs/execpolicy/src/hia_native_example_validation_admission.rs",
    "codex-rs/execpolicy/src/example_validation_tests.rs",
    "codex-rs/execpolicy/src/hia_native_example_validation_wire_tests.rs",
    "hia/example_validation.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/validate.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "hia/tests/test_example_validation_abi.py",
    "hia/tests/example_validation_common.py",
    "hia/tests/example_validation_oracle.py",
    "hia/tests/example_validation_workspace.py",
    "hia/tests/test_example_validation_workspace.py",
    "hia/tests/example_validation_raw.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/fixtures/example_validation/types.rs",
    "hia/tests/fixtures/example_validation/observer.rs",
    "hia/tests/fixtures/example_validation/records.rs",
    "hia/tests/fixtures/example_validation/driver.rs",
    "hia/tests/fixtures/example_validation/cases.py",
    "hia/tests/fixtures/example_validation/originals.json",
    "hia/tests/fixtures/example_validation/original-commit.raw",
    "hia/tests/fixtures/example_validation/default_projection.json",
)
INPUT_SHA256 = "7e209a1fc8fc1d525fe23f24dccccfe291d1fc8619b0d50fa0fa0f512e2f2667"
INPUT_BYTES = 6697751
INPUT_CASES = 1231


def admit_native_build(library, args, report):
    # The shared helper initializes its own input set. Preserve tool custody
    # and retain partially admitted native inputs even when admission fails.
    native_report = {"inputs": {}}
    try:
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, native_report)
    finally:
        conflicts = []
        inputs = report.setdefault("inputs", {})
        for path, digest in native_report["inputs"].items():
            previous = inputs.setdefault(path, digest)
            if previous != digest:
                conflicts.append(path)
        assert not conflicts, ("conflicting native input identities", conflicts)
    report.update({key: value for key, value in native_report.items() if key != "inputs"})


def admit_sources(library, args, report):
    admit_native_build(library, args, report)
    build = json.loads((library / "build.json").read_bytes())
    assert set(NATIVE_MODULES) <= set(build["modules"])
    contract_path = ROOT / "hia/example_validation.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    track(report, contract_path)
    assert contract["schema"] == "codex.hia.example-validation-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert contract["state_bytes"] == 128 and contract["request_bytes"] == 192
    assert contract["response_bytes"] == 352 and contract["workspace_bytes"] == 0
    assert contract["original_source_manifest_sha256"] == ORIGINAL_MANIFEST_SHA256
    frozen = originals(report)
    expected_paths = set(frozen) | set(NEW_SOURCE_PATHS)
    rows = contract["qualification_sources"]
    assert len(rows) == len({row["path"] for row in rows}) == len(expected_paths)
    assert {row["path"] for row in rows} == expected_paths
    for row in rows:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        actual = track(report, ROOT / row["path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), row
    kernel = identity(ROOT / "hia/example_validation.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    for path in (library / "example_validation.so", library / "libcodex_hia_example_validation.so",
                 library / "libcodex_hia_example_validation.a"):
        track(report, path)
    default_projection(report, frozen)
    return frozen


def execute(args, report, work):
    assert sys.platform == "linux" and platform.machine() in ("x86_64", "amd64")
    assert sys.maxsize == (1 << 63) - 1
    rustc = args.rustc.resolve(strict=True)
    cargo = args.cargo.resolve(strict=True)
    library = args.library_dir.resolve(strict=True)
    assert rustc.is_file() and cargo.is_file()
    environment = os.environ.copy()
    environment.update(RUSTC=str(rustc), PYTHONDONTWRITEBYTECODE="1",
                       GIT_TERMINAL_PROMPT="0", CARGO_NET_OFFLINE="true")
    track(report, rustc)
    track(report, cargo)
    track(report, Path(sys.executable).resolve(strict=True))
    version = command([rustc, "--version", "--verbose"], work, "rustc-version",
                      report, environment, timeout=30).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0"
    assert "host: x86_64-unknown-linux-gnu" in version
    report["rustc_version"] = version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot",
                          report, environment, timeout=30).read_text().strip())
    for path in sorted((sysroot / "lib").glob("*rustc_driver*")):
        track(report, path.resolve(strict=True))
    frozen = admit_sources(library, args, report)
    original_root = admit_original_workspace(
        report, args.original_source_root, args.original_tree_manifest, frozen,
        revision=ORIGINAL_REVISION, tree=ORIGINAL_TREE, current_root=ROOT, work=work)
    spec = importlib.util.spec_from_file_location("execpolicy_whole_cases", FIXTURE / "cases.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    input_path = work / "complete-owner-input.jsonl"
    manifest = module.write(input_path)
    assert (manifest["cases"], manifest["bytes"], manifest["sha256"]) == (
        INPUT_CASES, INPUT_BYTES, INPUT_SHA256)
    assert manifest["largest_case_bytes"] > 1024 * 1024
    assert not manifest["expected_results_embedded"]
    manifest_path = work / "complete-input-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    report["whole_object_input"] = track(report, input_path)
    report["whole_object_input_manifest"] = track(report, manifest_path)
    versions = capture_dependencies(work, library, rustc, cargo, report, environment,
                                    original_root=original_root)
    compile_and_execute(work, library, rustc, versions, frozen, input_path, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "example_validation_raw.py", library, raw_report],
            work, "both-native-exports", report, environment, timeout=60)
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.example-validation-raw.v1" and raw["passed"] is True
    assert raw["cross_export_equality_is_not_a_replacement_oracle"] is True
    assert {row["symbol"] for row in raw["symbols"]} == {"f0", "codex_hia_example_validation"}
    assert len(raw["symbols"]) == 2
    for row in raw["symbols"]:
        assert row["attempted"] == row["verified"]
        actual = track(report, Path(row["transcript"]))
        assert (actual["bytes"], actual["sha256"]) == (row["bytes"], row["sha256"])
    report["raw_report"] = track(report, raw_report)
    report["native_calls"] = raw["native_calls"]
    report["original_cases"] = INPUT_CASES
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    original_root = os.environ.get("HIA_EXAMPLE_ORIGINAL_SOURCE_ROOT")
    original_manifest = os.environ.get("HIA_EXAMPLE_ORIGINAL_TREE_MANIFEST")
    parser.add_argument("--original-source-root", type=Path, default=original_root,
                        required=original_root is None)
    parser.add_argument("--original-tree-manifest", type=Path, default=original_manifest,
                        required=original_manifest is None)
    args = parser.parse_args()
    args.report = args.report.resolve()
    work = args.report.with_suffix(".artifacts")
    assert not args.report.exists() and not work.exists()
    assert args.report != ROOT and ROOT not in args.report.parents
    args.report.parent.mkdir(parents=True, exist_ok=True)
    work.mkdir(mode=0o700)
    report = dict(
        schema="codex.hia.example-validation-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_oracle_executed=False,
        actual_current_default_and_native_owner_executed=False,
        whole_execpolicy_owner_qualified=False,
        complete_original_crate_tests_executed=False,
        full_core_consumer_qualified=False,
        full_product_migration=False,
        semantic_reference="Complete fixed420e Rust owner, retained real objects and ordered callbacks; six current/original configurations, no Python expected policy result.",
    )
    started = time.monotonic()
    failure = None
    try:
        execute(args, report, work)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        try:
            report["inputs_unchanged"] = recheck(report)
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        try:
            report["original_workspace_unchanged"] = recheck_original_workspace(report)
        except BaseException as error:
            report.update(passed=False, original_workspace_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(json.dumps(dict(passed=report["passed"], report=str(args.report),
                              sha256=identity(args.report)["sha256"])))
    return 0 if report["passed"] and failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
