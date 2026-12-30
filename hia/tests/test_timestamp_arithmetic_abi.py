#!/usr/bin/env python3
"""Six whole Timestamp arithmetic configurations and both native exports."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time

from timestamp_arithmetic_common import ROOT, command, identity, recheck, track
from timestamp_arithmetic_oracle import capture_dependencies, compile_and_execute
from timestamp_arithmetic_sources import FIXTURE, ORIGINAL_MANIFEST_SHA256, default_projection, originals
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
    "hia/timestamp_arithmetic.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/validate.py", "hia/consumer_manifest.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic_tests.rs",
    "codex-rs/utils/time/src/timestamp_arithmetic_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_arithmetic.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "hia/tests/test_timestamp_arithmetic_abi.py",
    "hia/tests/test_timestamp_arithmetic_discovery.py",
    "hia/tests/timestamp_arithmetic_common.py",
    "hia/tests/timestamp_arithmetic_oracle.py",
    "hia/tests/timestamp_arithmetic_sources.py",
    "hia/tests/timestamp_arithmetic_raw.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/fixtures/timestamp_arithmetic/driver.rs.txt",
    "hia/tests/fixtures/timestamp_arithmetic/cases.py",
    "hia/tests/fixtures/timestamp_arithmetic/input-manifest.json",
    "hia/tests/fixtures/timestamp_arithmetic/inputs.tsv",
    "hia/tests/fixtures/timestamp_arithmetic/default_projection.json",
    "hia/tests/fixtures/timestamp_arithmetic/originals.json",
    "hia/tests/fixtures/timestamp_arithmetic/original-commit.raw",
)
INPUT_SHA256 = "e4107448a82818e000ff8c11deaf31b9e08cbd379048b72c63299e3e31a9dbee"
CASES = 60692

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
    assert "timestamp_arithmetic" in build["modules"]
    contract_path = ROOT / "hia/timestamp_arithmetic.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.timestamp-arithmetic-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert (contract["request_bytes"], contract["response_bytes"], contract["workspace_bytes"]) == (64, 72, 0)
    assert contract["operation_codes"] == {"checked_add": 1, "checked_sub": 2, "signed_duration_since": 3}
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
    kernel = identity(ROOT / "hia/timestamp_arithmetic.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    for name in ("timestamp_arithmetic.so", "libcodex_hia_timestamp_arithmetic.so",
                 "libcodex_hia_timestamp_arithmetic.a"):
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
    spec = importlib.util.spec_from_file_location("timestamp_arithmetic_whole_cases", FIXTURE / "cases.py")
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    inputs = work / "complete-arithmetic-inputs.tsv"
    manifest = cases.write(inputs)
    assert (manifest["cases"], manifest["bytes"], manifest["sha256"]) == (CASES, 3134549, INPUT_SHA256)
    assert manifest["operations"] == {"1": 23376, "2": 23376, "3": 13940}
    assert manifest["left_leap_fraction_inputs"] == 12356
    assert manifest["duration_min_seconds_inputs"] == manifest["duration_max_seconds_inputs"] == 648
    assert manifest["cross_date_difference_inputs"] == 11641
    assert manifest["timestamp_lower_edge_inputs"] == 537
    assert manifest["timestamp_upper_edge_inputs"] == 1253
    assert manifest == json.loads((FIXTURE / "input-manifest.json").read_bytes())
    assert inputs.read_bytes() == (FIXTURE / "inputs.tsv").read_bytes()
    assert manifest["expected_results_embedded"] is False
    report["complete_input"] = track(report, inputs)
    report["complete_input_manifest"] = manifest
    versions = capture_dependencies(work, library, rustc, cargo, report, environment)
    reference = compile_and_execute(work, library, rustc, versions, frozen, inputs, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "timestamp_arithmetic_raw.py",
             library, inputs, reference, raw_report], work,
            "both-native-exports", report, environment, timeout=60)
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.timestamp-arithmetic-raw.v1" and raw["passed"] is True
    assert raw["skipped"] == raw["retries"] == 0 and raw["inputs_unchanged"] is True
    assert len(raw["symbols"]) == 2
    assert {row["symbol"] for row in raw["symbols"]} == {"f0", "codex_hia_timestamp_arithmetic"}
    assert raw["original_rust_arithmetic_cases"] == CASES
    assert raw["malformed_source_cases"] == 101
    assert raw["concurrent_calls_per_symbol"] == 256
    assert raw["out_of_range_extents_used_only_small_live_guarded_allocations"] is True

    def admit_artifact(row):
        path = Path(row["path"]).resolve(strict=True)
        assert path.is_relative_to(work), path
        actual = track(report, path)
        assert all(actual[key] == row[key] for key in ("path", "bytes", "sha256")), row

    for row in raw["symbols"]:
        assert row["attempted"] == row["verified"]
        assert row["verified"] == {
            "original-rust": CASES, "short-output": 360, "output-tail": 20,
            "maximum-output": 1, "malformed": 404, "workspace": 12,
            "declared-extent": 9, "concurrent": 256,
        }
        admit_artifact(row["transcript"])
    assert raw["native_calls"] == raw["native_attempts_observed"] == 123508
    assert len(raw["all_transcripts"]) == 2
    for row in raw["all_transcripts"]:
        admit_artifact(row)
    evidence = raw["source_evidence"]
    assert evidence["complete_frame_inventory_unchanged"] is True
    assert evidence["unique_frames"] == len(evidence["files"])
    assert evidence["bytes"] == sum(row["bytes"] for row in evidence["files"])
    admit_artifact(evidence["manifest"])
    retained = json.loads(Path(evidence["manifest"]["path"]).read_bytes())
    assert retained["schema"] == "codex.hia.timestamp-arithmetic-frames.v1"
    assert retained["complete_frames_retained"] is True and retained["files"] == evidence["files"]
    for row in evidence["files"]:
        admit_artifact(row)
    report["raw_report"] = track(report, raw_report)
    report["raw_source_evidence"] = evidence
    report["native_calls"] = raw["native_calls"]
    report["original_cases"] = CASES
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
        schema="codex.hia.timestamp-arithmetic-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_arithmetic_executed=False, current_default_and_native_arithmetic_executed=False,
        whole_time_owner_qualified=False, original_full_crate_tests_executed=False,
        full_product_migration=False,
        semantic_reference="Complete unchanged fixed fae Timestamp/Duration crate; six actual Rust configurations and both HIA exports compare all 60692 exact 72-byte arithmetic result frames and complete textual object observations.",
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
