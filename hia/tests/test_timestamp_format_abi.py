#!/usr/bin/env python3
"""Six complete Time formatting profiles and both native exports, with full binary replay."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import struct
import sys
import time

from timestamp_format_common import ROOT, command, identity, recheck, track
from timestamp_format_oracle import capture_dependencies, compile_and_execute
from timestamp_format_sources import FIXTURE, ORIGINAL_MANIFEST_SHA256, default_projection, originals
from test_network_host_abi import native_inputs

HERE = Path(__file__).resolve().parent
EXTRA_SOURCE_PATHS = (
    "hia/timestamp_calendar.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_calendar.rs",
    "hia/timestamp_arithmetic.hepta", "hia/timestamp_arithmetic.buffer_contract.json",
    "hia/timestamp_epoch.hepta", "hia/timestamp_epoch.buffer_contract.json",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_arithmetic_tests.rs",
    "codex-rs/utils/time/src/timestamp_arithmetic_tests.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_epoch.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_epoch_tests.rs",
    "codex-rs/utils/time/src/timestamp_epoch_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_arithmetic.rs",
    "codex-rs/utils/hia-native/src/timestamp_epoch.rs",
    "hia/timestamp_format.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/validate.py", "hia/consumer_manifest.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_format.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_format_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_format.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "hia/tests/test_timestamp_format_abi.py",
    "hia/tests/test_timestamp_format_discovery.py",
    "hia/tests/timestamp_format_common.py",
    "hia/tests/timestamp_format_oracle.py",
    "hia/tests/timestamp_format_sources.py",
    "hia/tests/timestamp_format_raw.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/fixtures/timestamp_format/driver.rs.txt",
    "hia/tests/fixtures/timestamp_format/cases.py",
    "hia/tests/fixtures/timestamp_format/year-seeds.tsv",
    "hia/tests/fixtures/timestamp_format/input-manifest.json",
    "hia/tests/fixtures/timestamp_format/inputs.tsv",
    "hia/tests/fixtures/timestamp_format/default_projection.json",
    "hia/tests/fixtures/timestamp_format/originals.json",
    "hia/tests/fixtures/timestamp_format/original-commit.raw",
)
INPUT_SHA256 = "cf851738788f26e805c0854a216841e7e13b0cabf9906890936d071fb9b3dfb9"
SEED_SHA256 = "0b96134e1872780b80bf6fc8df070f3bec9be8d9c14d089f54d49bb6a83ac9a4"
CASES = 562086

def admit_sources(library, args, report):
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
    assert "timestamp_format" in build["modules"]
    contract_path = ROOT / "hia/timestamp_format.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.timestamp-format-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert (contract["request_bytes"], contract["response_header_bytes"],
            contract["maximum_response_bytes"], contract["workspace_bytes"]) == (64, 64, 102, 0)
    assert contract["operations"] == {
        "display": 9, "rfc3339": 8, "utc_compact": 6, "utc_date": 1,
        "utc_date_path": 5, "utc_date_time": 3, "utc_date_time_utc": 4,
        "utc_filename": 7, "utc_time": 2}
    assert contract["precision"] == {"auto_si": 4, "micros": 2, "millis": 1, "nanos": 3, "secs": 0}
    assert contract["all_request_words_loaded_before_output_write"] is True
    assert contract["failure_writes"] is False
    assert contract["invalid"] == 0xffffffff and contract["short_output"] == 0xfffffffe
    assert contract["maximum_declared_output_extent"] == 1048576
    assert (contract["minimum_seconds"], contract["maximum_seconds"], contract["nanoseconds_less_than"]) == (-8334601228800, 8210266876799, 2000000000)
    assert contract["non_rfc_options_must_be_zero"] is True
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
    kernel = identity(ROOT / "hia/timestamp_format.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    for name in ("timestamp_format.so", "libcodex_hia_timestamp_format.so",
                 "libcodex_hia_timestamp_format.a"):
        track(report, library / name)
    default_projection(report, frozen)
    return frozen

def admit_raw(work, raw_report, report):
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.timestamp-format-raw.v1" and raw["passed"] is True
    assert raw["skipped"] == raw["retries"] == 0 and raw["inputs_unchanged"] is True
    assert raw.get("input_recheck_failures") == []
    assert len(raw["symbols"]) == 2
    assert {row["symbol"] for row in raw["symbols"]} == {"f0", "codex_hia_timestamp_format"}
    assert raw["original_rust_format_cases"] == CASES
    assert raw["original_result_counts"] == {"accepted": 511164, "refused": 50922}
    assert raw["format_variants"] == 18
    assert raw["malformed_source_cases"] == 194
    assert (raw["concurrent_workers"], raw["concurrent_calls_per_symbol"]) == (8, 256)
    assert raw["out_of_range_extents_used_only_small_live_guarded_allocations"] is True
    keys = [tuple(key) for key in raw["representative_keys"]]
    assert keys == sorted(set(keys))
    variants = {(op, 0, 0) for op in (1, 2, 3, 4, 5, 6, 7, 9)}
    variants |= {(8, precision, z) for precision in range(5) for z in range(2)}
    assert {key[:3] for key in keys} == variants
    assert all(len(key) == 4 and 65 <= key[3] <= 102 for key in keys)
    expected_counts = {"1": CASES, "2": sum(key[3] for key in keys), "3": 4 * len(keys),
                       "4": 1, "5": 4 * 194, "6": 12, "7": 9, "8": 256}
    assert raw["expected_verified_per_symbol"] == expected_counts
    total = sum(expected_counts.values())
    all_files = {}

    def artifact(row):
        assert set(row) == {"path", "bytes", "sha256"}
        path = Path(row["path"]).resolve(strict=True)
        assert path.is_relative_to(work), path
        actual = track(report, path)
        assert all(actual[key] == row[key] for key in row), row
        old = all_files.setdefault(row["path"], row)
        assert old == row

    def journal(row, files, records):
        artifact(row)
        value = json.loads(Path(row["path"]).read_bytes())
        assert value["schema"] == "codex.hia.timestamp-format-binary-journal.v1"
        assert value["records"] == records
        assert value["all_record_bytes_retained"] is True and value["complete_offset_index"] is True
        assert (value["data_magic"], value["index_magic"]) == ("HTFMTB01", "HTFMTI01")
        soft, hard = value["original_fsize_limits"]
        assert value["part_limit_bytes"] <= 64 * 1024 * 1024
        assert soft == -1 or value["part_limit_bytes"] <= soft
        expected_files = []
        count = 0
        for number, part in enumerate(value["parts"]):
            assert part["part"] == number and part["first_record"] == count and part["records"] > 0
            assert part["index"]["bytes"] == 8 + 16 * part["records"]
            for key in ("data", "index"):
                artifact(part[key])
                assert part[key]["bytes"] <= value["part_limit_bytes"]
                expected_files.append(part[key])
            count += part["records"]
        assert count == records and expected_files == files

    transcripts = []
    for row in raw["symbols"]:
        assert row["attempted"] == row["verified"] == expected_counts
        assert row["records"] == total
        journal(row["transcript"], row["transcript_files"], total)
        replay = raw["full_record_replays"][row["symbol"]]
        assert replay == dict(records=total, all_records_equal=True,
                              complete_original_rust_answers_reloaded=True, concurrent_ids_complete=True)
        transcripts.append(row["transcript"])
    assert raw["all_transcripts"] == transcripts
    assert raw["native_calls"] == raw["native_attempts_observed"] == 2 * total
    evidence = raw["source_evidence"]
    assert evidence["complete_frames_retained"] is True
    assert evidence["complete_offset_index"] is True
    assert evidence["complete_frame_inventory_unchanged"] is True
    assert evidence["frame_records"] == total
    assert evidence["full_frame_replay"] == raw["complete_frame_replay"] == dict(records=total, all_bytes_equal=True)
    journal(evidence["manifest"], evidence["files"], total)
    claimed = raw["all_binary_evidence_files"]
    assert len(claimed) == len({row["path"] for row in claimed})
    assert {row["path"]: row for row in claimed} == all_files
    assert raw["binary_evidence_bytes"] == sum(row["bytes"] for row in claimed)
    report["raw_report"] = track(report, raw_report)
    report["raw_source_evidence"] = evidence
    report["raw_binary_evidence"] = claimed
    report["native_calls"] = raw["native_calls"]
    report["raw_calls_per_symbol"] = expected_counts
    report["complete_raw_call_replays"] = raw["full_record_replays"]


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
    seeds = FIXTURE / "year-seeds.tsv"
    seed_identity = track(report, seeds)
    assert (seed_identity["bytes"], seed_identity["sha256"]) == (8943, SEED_SHA256)
    assert sum(1 for _ in seeds.open("rb")) == 290
    spec = importlib.util.spec_from_file_location("timestamp_format_whole_cases", FIXTURE / "cases.py")
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    inputs = work / "complete-format-inputs.tsv"
    manifest = cases.write(seeds, inputs)
    assert (manifest["cases"], manifest["bytes"], manifest["sha256"]) == (CASES, 15202167, INPUT_SHA256)
    assert manifest == json.loads((FIXTURE / "input-manifest.json").read_bytes())
    assert inputs.read_bytes() == (FIXTURE / "inputs.tsv").read_bytes()
    assert manifest["expected_results_embedded"] is False and manifest["native_calls"] == 0
    assert manifest["positive_cycle_days"] == manifest["negative_cycle_days"] == 146097
    assert set(manifest["operations"]) == {str(op) for op in range(1, 10)}
    assert set(manifest["rfc_precision_and_suffix"]) == {f"{p}:{z}" for p in range(5) for z in range(2)}
    report["complete_input"] = track(report, inputs)
    report["complete_input_manifest"] = manifest
    versions = capture_dependencies(work, library, rustc, cargo, report, environment)
    reference = compile_and_execute(work, library, rustc, versions, frozen, inputs, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "timestamp_format_raw.py",
             library, inputs, reference, raw_report], work,
            "both-native-exports", report, environment, timeout=60)
    admit_raw(work, raw_report, report)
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
        schema="codex.hia.timestamp-format-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_format_executed=False, current_default_and_native_format_executed=False,
        whole_time_owner_qualified=False, original_full_crate_tests_executed=False,
        full_product_migration=False,
        semantic_reference="Complete unchanged fixed fae Time crate; six actual Rust configurations compare every response and Debug/Serialize observation for 562086 formatting inputs, and both real HIA exports replay every full string plus guarded ABI boundaries. Extra AutoSi, Debug and Serialize calls are counted at the real symbol; whole-crate owner tests remain separate.",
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
