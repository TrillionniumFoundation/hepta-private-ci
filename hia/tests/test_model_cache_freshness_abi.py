#!/usr/bin/env python3
"""Six original Rust cache configurations, paired native dependencies, and both HIA exports."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time

from model_cache_freshness_common import ROOT, command, identity, recheck, track
from model_cache_freshness_oracle import capture_dependencies, compile_and_execute
from model_cache_freshness_sources import FIXTURE, ORIGINAL_MANIFEST_SHA256, default_projection, originals
from test_network_host_abi import native_inputs

HERE = Path(__file__).resolve().parent
EXTRA_SOURCE_PATHS = (
    "hia/timestamp_calendar.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_calendar.rs",
    "hia/timestamp_format.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_format.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_format_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_format.rs",
    "hia/timestamp_epoch.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_epoch.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_epoch_tests.rs",
    "codex-rs/utils/time/src/timestamp_epoch_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_epoch.rs",
    "hia/timestamp_arithmetic.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic_tests.rs",
    "codex-rs/utils/time/src/timestamp_arithmetic_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_arithmetic.rs",
    "hia/timestamp_validation.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_validation.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_validation_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_validation.rs",
    "codex-rs/app-server/Cargo.toml",
    "codex-rs/cli/Cargo.toml",
    "codex-rs/core/Cargo.toml",
    "codex-rs/exec/Cargo.toml",
    "codex-rs/tui/Cargo.toml",
    "hia/tests/fixtures/timestamp_deadline/default_projection.json",
    "hia/model_cache_freshness.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/validate.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "codex-rs/models-manager/src/hia_native_model_cache_freshness.rs",
    "codex-rs/utils/hia-native/src/model_cache_freshness.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "hia/tests/test_model_cache_freshness_abi.py",
    "hia/tests/test_model_cache_freshness_discovery.py",
    "hia/tests/test_model_cache_freshness_dependencies.py",
    "hia/tests/model_cache_freshness_common.py",
    "hia/tests/model_cache_freshness_oracle.py",
    "hia/tests/model_cache_freshness_sources.py",
    "hia/tests/model_cache_freshness_raw.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/fixtures/model_cache_freshness/clock.rs",
    "hia/tests/fixtures/model_cache_freshness/file_observer.rs",
    "hia/tests/fixtures/model_cache_freshness/driver.rs",
    "hia/tests/fixtures/model_cache_freshness/numeric_reference.rs",
    "hia/tests/fixtures/model_cache_freshness/cases.py",
    "hia/tests/fixtures/model_cache_freshness/originals.json",
    "hia/tests/fixtures/model_cache_freshness/original-commit.raw",
    "hia/tests/fixtures/model_metadata_lookup/default_projection.json",
)
INPUT_SHA256 = "bdba1264582b6973be1b4ac11fa2e80280a3c85acae39dbc1e7920b91cbf37c9"

def admit_sources(library, args, report):
    # The existing helper initializes its own inputs; keep prior tool identities.
    native_report = {}
    try:
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, native_report)
    finally:
        conflicts = []
        for path, digest in native_report.pop("inputs", {}).items():
            previous = report["inputs"].setdefault(path, digest)
            if previous != digest:
                conflicts.append({"path": path, "previous": previous, "native": digest})
        report["native_artifact_admission"] = native_report
        if conflicts:
            report["native_input_conflicts"] = conflicts
            raise AssertionError(f"native input identity conflicts: {conflicts}")
    build = json.loads((library / "build.json").read_bytes())
    assert "model_cache_freshness" in build["modules"]
    contract_path = ROOT / "hia/model_cache_freshness.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.model-cache-freshness-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert (contract["request_bytes"], contract["response_bytes"], contract["workspace_bytes"]) == (80, 128, 0)
    assert contract["original_source_manifest_sha256"] == ORIGINAL_MANIFEST_SHA256
    frozen = originals(report)
    expected_paths = set(frozen) | set(EXTRA_SOURCE_PATHS)
    rows = contract["qualification_sources"]
    assert len(rows) == len({row["path"] for row in rows}) == len(expected_paths)
    assert {row["path"] for row in rows} == expected_paths
    for row in rows:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        actual = track(report, ROOT / row["path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), row
    kernel = identity(ROOT / "hia/model_cache_freshness.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    for name in ("model_cache_freshness.so", "libcodex_hia_model_cache_freshness.so",
                 "libcodex_hia_model_cache_freshness.a"):
        track(report, library / name)
    default_projection(report, frozen)
    return frozen

def execute(args, report, work):
    assert sys.platform == "linux" and platform.machine() in ("x86_64", "amd64")
    assert sys.maxsize == (1 << 63) - 1
    rustc = args.rustc.resolve(strict=True)
    cargo = args.cargo.resolve(strict=True)
    library = args.library_dir.resolve(strict=True)
    environment = os.environ.copy()
    environment.update(RUSTC=str(rustc), PYTHONDONTWRITEBYTECODE="1",
                       GIT_TERMINAL_PROMPT="0", CARGO_NET_OFFLINE="true")
    for path in (rustc, cargo, Path(sys.executable).resolve(strict=True)):
        track(report, path)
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
    spec = importlib.util.spec_from_file_location("model_cache_whole_cases", FIXTURE / "cases.py")
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    inputs = work / "complete-cache-input.jsonl"
    manifest = cases.write(inputs, FIXTURE / "originals/codex-rs/models-manager/models.json.txt")
    assert (manifest["cases"], manifest["whole_object_cases"], manifest["numeric_reference_cases"],
            manifest["bytes"], manifest["sha256"]) == (1837, 744, 1093, 5108882, INPUT_SHA256)
    assert manifest["largest_case_bytes"] > 1024 * 1024 and not manifest["expected_results_embedded"]
    report["whole_object_input"] = track(report, inputs)
    report["whole_object_input_manifest"] = manifest
    versions = capture_dependencies(work, library, rustc, cargo, report, environment)
    reference = compile_and_execute(work, library, rustc, versions, frozen, inputs, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "model_cache_freshness_raw.py",
             library, inputs, reference, raw_report], work,
            "both-native-exports", report, environment, timeout=60)
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.model-cache-freshness-raw.v1" and raw["passed"] is True
    assert len(raw["symbols"]) == 2
    assert {row["symbol"] for row in raw["symbols"]} == {"f0", "codex_hia_model_cache_freshness"}
    assert raw["original_rust_numeric_cases"] == 1093
    for row in raw["symbols"]:
        assert row["attempted"] == row["verified"]
        actual = track(report, Path(row["transcript"]))
        assert (actual["bytes"], actual["sha256"]) == (row["bytes"], row["sha256"])
    report["raw_report"] = track(report, raw_report)
    report["native_calls"] = raw["native_calls"]
    report["original_cases"] = 1837
    report["passed"] = True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    work = args.report.with_suffix(".artifacts")
    assert not args.report.exists() and not work.exists()
    assert args.report != ROOT and ROOT not in args.report.parents
    args.report.parent.mkdir(parents=True, exist_ok=True)
    work.mkdir(mode=0o700)
    report = dict(
        schema="codex.hia.model-cache-freshness-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_cache_executed=False, current_default_and_native_cache_executed=False,
        original_cache_with_native_dependencies_executed=False,
        whole_models_manager_owner_qualified=False, original_full_crate_tests_executed=False,
        full_product_migration=False,
        semantic_reference="Complete fixed518f cache source and real Timestamp/ModelInfo types; all six original Rust configurations plus two historical-cache executions with the exact native dependency graph, with complete object, file and clock observations.",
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
        report["elapsed_seconds"] = time.monotonic() - started
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(json.dumps(dict(passed=report["passed"], report=str(args.report),
                              sha256=identity(args.report)["sha256"])))
    return 0 if report["passed"] and failure is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
