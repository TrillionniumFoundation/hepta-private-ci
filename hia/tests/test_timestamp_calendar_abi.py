#!/usr/bin/env python3
"""Six complete Time calendar construction profiles and both native exports, with full binary replay."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import struct
import sys
import time

from timestamp_calendar_common import ROOT, command, identity, recheck, track
from timestamp_calendar_oracle import capture_dependencies, compile_and_execute
from timestamp_calendar_raw import SAMPLE_KEYS as REQUIRED_RAW_REPRESENTATIVES
from timestamp_calendar_sources import FIXTURE, ORIGINAL_MANIFEST_SHA256, default_projection, originals
from test_network_host_abi import native_inputs

HERE = Path(__file__).resolve().parent
EXTRA_SOURCE_PATHS = (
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
    "hia/timestamp_format.hepta", "hia/timestamp_format.buffer_contract.json",
    "codex-rs/utils/time/src/hia_native_timestamp_format.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_format_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_format.rs",
    "hia/timestamp_calendar.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/validate.py", "hia/consumer_manifest.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_calendar_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_calendar.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "hia/tests/test_timestamp_calendar_abi.py",
    "hia/tests/test_timestamp_calendar_discovery.py",
    "hia/tests/timestamp_calendar_common.py",
    "hia/tests/timestamp_calendar_oracle.py",
    "hia/tests/timestamp_calendar_sources.py",
    "hia/tests/timestamp_calendar_raw.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/fixtures/timestamp_calendar/driver.rs.txt",
    "hia/tests/fixtures/timestamp_calendar/cases.py",
    "hia/tests/fixtures/timestamp_calendar/input-manifest.json",
    "hia/tests/fixtures/timestamp_calendar/inputs.tsv",
    "hia/tests/fixtures/timestamp_calendar/default_projection.json",
    "hia/tests/fixtures/timestamp_calendar/originals.json",
    "hia/tests/fixtures/timestamp_calendar/original-commit.raw",
)
INPUT_SHA256 = "05f4d66b78a47dd137095fa0ab96713b1c55258487b5219158c6a5d49de28f9b"
CASES = 858205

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
    assert "timestamp_calendar" in build["modules"]
    contract_path = ROOT / "hia/timestamp_calendar.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.timestamp-calendar-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert (contract["request_bytes"], contract["response_bytes"],
            contract["workspace_bytes"], contract["maximum_output"]) == (80, 96, 0, 1048576)
    assert contract["operations"] == {"1": "Timestamp::from_ymd_hms"}
    assert contract["malformed"] == 0xffffffff and contract["short_output"] == 0xfffffffe
    assert contract["invalid_calendar"] == "success frame with present0 and canonical zero result"
    assert contract["precedence"] == "malformed before capacity; no error writes"
    assert contract["source_output_must_be_disjoint"] is True
    assert contract["all_request_words_loaded_before_output_write"] is True
    assert contract["failure_writes"] is False
    assert (contract["minimum_year"], contract["maximum_year"],
            contract["minimum_seconds"], contract["maximum_seconds"]) == (
        -262143, 262142, -8334601228800, 8210266876799)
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
    kernel = identity(ROOT / "hia/timestamp_calendar.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    for name in ("timestamp_calendar.so", "libcodex_hia_timestamp_calendar.so",
                 "libcodex_hia_timestamp_calendar.a"):
        track(report, library / name)
    default_projection(report, frozen)
    return frozen

def admit_raw(work, raw_report, report):
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.timestamp-calendar-raw.v1" and raw["passed"] is True
    assert raw["skipped"] == raw["retries"] == 0 and raw["inputs_unchanged"] is True
    assert raw.get("input_recheck_failures") == []
    assert len(raw["symbols"]) == 2
    assert {row["symbol"] for row in raw["symbols"]} == {"f0", "codex_hia_timestamp_calendar"}
    assert raw["original_rust_calendar_cases"] == CASES
    assert raw["original_result_counts"] == {"accepted": 422452, "refused": 435753}
    assert raw["calendar_representatives"] == 21
    assert raw["business_none_is_a_successful_96_byte_reply"] is True
    assert raw["malformed_source_cases"] == 24
    assert (raw["concurrent_workers"], raw["concurrent_calls_per_symbol"]) == (8, 256)
    assert raw["concurrent_pointer_alignments"] == [0, 1, 2, 3]
    assert raw["out_of_range_extents_used_only_small_live_guarded_allocations"] is True
    assert raw["original_diagnostic_calls_per_symbol_retained"] == 860752
    assert raw["additional_physical_buffer_cases_per_symbol"] == 172
    keys = [tuple(key) for key in raw["representative_keys"]]
    assert keys == sorted(REQUIRED_RAW_REPRESENTATIVES) and len(keys) == 21
    expected_counts = {"1": CASES, "2": 21 * 96, "3": 21, "4": 21, "5": 2,
                       "6": 24 * 2, "7": 85 * 2, "8": 5 * 2, "9": 3, "10": 256,
                       "11": 80 * 2, "12": 3 * 2, "13": 3 * 2}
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
        assert value["schema"] == "codex.hia.timestamp-calendar-binary-journal.v1"
        assert value["records"] == records
        assert value["all_record_bytes_retained"] is True and value["complete_offset_index"] is True
        assert (value["data_magic"], value["index_magic"]) == ("HTCALB01", "HTCALI01")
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
    spec = importlib.util.spec_from_file_location("timestamp_calendar_whole_cases", FIXTURE / "cases.py")
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    inputs = work / "complete-calendar-inputs.tsv"
    manifest = cases.write(inputs)
    assert (manifest["cases"], manifest["bytes"], manifest["sha256"]) == (CASES, 17226206, INPUT_SHA256)
    assert manifest == json.loads((FIXTURE / "input-manifest.json").read_bytes())
    assert inputs.read_bytes() == (FIXTURE / "inputs.tsv").read_bytes()
    assert manifest["expected_results_embedded"] is False and manifest["native_calls"] == 0
    assert manifest["families"] == {
        "negative-complete-calendar-cycle": 146097, "positive-complete-calendar-cycle": 146097,
        "every-supported-year-february-29": 524286, "calendar-and-integer-boundaries": 41650,
        "individual-component-boundaries": 75}
    report["complete_input"] = track(report, inputs)
    report["complete_input_manifest"] = manifest
    versions = capture_dependencies(work, library, rustc, cargo, report, environment)
    reference = compile_and_execute(work, library, rustc, versions, frozen, inputs, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "timestamp_calendar_raw.py",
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
        schema="codex.hia.timestamp-calendar-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_calendar_executed=False, current_default_and_native_calendar_executed=False,
        whole_time_owner_qualified=False, original_full_crate_tests_executed=False,
        full_product_migration=False,
        semantic_reference="Complete unchanged fixed fae Time crate; six actual Rust configurations compare every 96-byte constructor result and whole Timestamp observation for 858205 calendar inputs. Both actual HIA exports retain every input/output and original guarded boundary case. Native constructor calls, including None, are counted at the real symbol; whole-crate owner tests remain separate.",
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
