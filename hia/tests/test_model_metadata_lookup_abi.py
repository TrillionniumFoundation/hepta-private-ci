#!/usr/bin/env python3
"""Six complete ModelInfo configurations and both actual lookup exports."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import stat
import sys
import time

from model_metadata_lookup_common import ROOT, command, identity, recheck, track
from model_metadata_lookup_oracle import CASES, capture_dependencies, compile_and_execute
from model_metadata_lookup_sources import FIXTURE, ORIGINAL_MANIFEST_SHA256, default_projection, originals
from test_network_host_abi import native_inputs
from native_producer_admission import native_mode

HERE = Path(__file__).resolve().parent
PROFILE = "model-metadata-owned-slice-extents-v1"
EXTRA_SOURCE_PATHS = (
    "hia/timestamp_validation.hepta",
    "codex-rs/utils/time/src/hia_native_timestamp_validation.rs",
    "codex-rs/utils/time/src/hia_native_timestamp_validation_tests.rs",
    "codex-rs/utils/hia-native/src/timestamp_validation.rs",
    "codex-rs/app-server/Cargo.toml",
    "codex-rs/cli/Cargo.toml",
    "codex-rs/core/Cargo.toml",
    "codex-rs/exec/Cargo.toml",
    "codex-rs/tui/Cargo.toml",
    "hia/model_metadata_lookup.hepta", "hia/toolchain.json", "hia/joint_module_roles.json",
    "hia/consumer_manifest.py", "hia/validate.py", "hia/BUILD.bazel", "hia/build.py", "hia/cargo_build.rs",
    "hia/cargo_native_producer.rs", "hia/cargo_native_source_batches.rs",
    "hia/cargo_native_source_transport.rs",
    "hia/native_link_receipt_backend.py", "hia/native_link_receipt.selection.json",
    "hia/cargo_native_link_receipt.rs", "hia/tests/native_link_receipt_admission.py",
    "hia/experimental/native_link_receipt/emit.hepta",
    "hia/experimental/native_link_receipt/contract.json",
    "hia/native_fd_link_receipt_backend.py", "hia/native_fd_link_receipt.selection.json",
    "hia/cargo_native_fd_link_receipt.rs", "hia/tests/native_fd_link_receipt_admission.py",
    "hia/experimental/native_fd_link_receipt/emit.hepta",
    "hia/experimental/native_fd_link_receipt/contract.json",
    "hia/cargo_native_archive.rs", "hia/cargo_native_elf_naming.rs",
    "hia/cargo_native_elf_remainders.rs", "hia/cargo_native_elf_shared.rs",
    "codex-rs/models-manager/src/hia_native_model_metadata_lookup.rs",
    "codex-rs/models-manager/src/hia_native_model_metadata_lookup_tests.rs",
    "codex-rs/utils/hia-native/src/model_metadata_lookup.rs",
    "codex-rs/utils/hia-native/src/model_metadata_lookup_tests.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "hia/tests/test_model_metadata_lookup_abi.py",
    "hia/tests/test_model_metadata_lookup_discovery.py",
    "hia/tests/model_cache_freshness_sources.py",
    "hia/tests/test_model_cache_freshness_abi.py",
    "hia/tests/model_metadata_lookup_common.py",
    "hia/tests/model_metadata_lookup_oracle.py",
    "hia/tests/model_metadata_lookup_sources.py",
    "hia/tests/model_metadata_lookup_raw.py",
    "hia/tests/test_network_host_abi.py",
    "hia/tests/native_producer_admission.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py",
    "hia/tests/fixtures/model_metadata_lookup/driver.rs.txt",
    "hia/tests/fixtures/model_metadata_lookup/driver_manager_bridge.rs.txt",
    "hia/tests/fixtures/model_metadata_lookup/driver_native_bridge.rs.txt",
    "hia/tests/fixtures/model_metadata_lookup/cases.py",
    "hia/tests/fixtures/model_metadata_lookup/default_projection.json",
    "hia/tests/fixtures/model_metadata_lookup/originals.json",
    "hia/tests/fixtures/model_metadata_lookup/original-commit.raw",
)
INPUT_SHA256 = "f707a2864a3d5ef97621935a286e0030736f40c0e869f8a41326f70da084c042"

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
    lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
    # Shared admission already binds the source producer, linkers and every image.
    source_producer = native_mode(build)
    assert source_producer or build["build_mode"] == "native-selfhost"
    assert [row["case"] for row in build["bootstrap_generations"]] == ["B1", "B2", "B3"]
    assert build["toolchain"] == lock
    expected_profiles = {
        "control_candidate_digest": "candidate-owned-slice-extents-v1",
        "model_metadata_lookup": PROFILE,
    }
    if "native_turn_capture_state" in lock["modules"]:
        expected_profiles["native_turn_capture_state"] = "worker-capture-state-owned-slice-extents-v1"
    assert lock["memory_profiles"] == build["toolchain"]["memory_profiles"] == expected_profiles
    assert lock["borrowed_buffer_capacity"] == 1_048_576
    assert lock.get("entry_profiles", {}).get("model_metadata_lookup", "borrowed-buffers-u32-v1") == "borrowed-buffers-u32-v1"
    row = build["modules"]["model_metadata_lookup"]
    assert row["entry_profile"] == "borrowed-buffers-u32-v1"
    assert row["memory_profile"] == PROFILE and "compilation" in row and "build" not in row
    contract_path = ROOT / "hia/model_metadata_lookup.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.model-metadata-lookup-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert (contract["response_bytes"], contract["workspace_bytes"]) == (64, 0)
    profile = contract["memory_profile"]
    assert profile["name"] == PROFILE and profile["maximum_buffer_extent"] == sys.maxsize
    assert profile["full_B3_required"] and profile["seed_only_rejected"] and profile["dedicated_bridge_required"]
    assert profile["over_1MiB_actual_object_gate_required"]
    assert not profile["existing_borrowed_invoke_changed"] and not profile["existing_locked_1MiB_profile_changed"]
    assert contract["original_source_manifest_sha256"] == ORIGINAL_MANIFEST_SHA256
    frozen = originals(report)
    manifest = json.loads((FIXTURE / "originals.json").read_bytes())
    expected_paths = set(frozen) | set(EXTRA_SOURCE_PATHS) | {row["fixture_path"] for row in manifest["files"]}
    rows = contract["qualification_sources"]
    assert len(rows) == len({row["path"] for row in rows}) == len(expected_paths)
    assert {row["path"] for row in rows} == expected_paths
    for row in rows:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        actual = track(report, ROOT / row["path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), row
    kernel = identity(ROOT / "hia/model_metadata_lookup.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    assert build["modules"]["model_metadata_lookup"]["source_sha256"] == kernel["sha256"]
    for name in ("model_metadata_lookup.so", "libcodex_hia_model_metadata_lookup.so",
                 "libcodex_hia_model_metadata_lookup.a"):
        track(report, library / name)
    default_projection(report, frozen)
    report["dedicated_extent_profile_admission"] = dict(
        name=PROFILE, maximum_actual_slice_extent=sys.maxsize,
        complete_B3=True, seed_only=False, original_generic_capacity=1_048_576,
        cargo_binding="Unchanged complete cargo_build helper binds the current lock, build driver, build report and actual object/archive; this gate additionally checks the exact module memory profile.",
    )
    return frozen

def retain_identity(report, row):
    assert set(row) == {"path", "bytes", "sha256"}
    path = Path(row["path"])
    metadata = path.lstat()
    assert stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1
    actual = track(report, path)
    assert all(actual[key] == row[key] for key in ("path", "bytes", "sha256"))
    return actual

def admit_raw(raw_report, library, inputs, reference, report):
    raw = json.loads(raw_report.read_bytes())
    assert raw["schema"] == "codex.hia.model-metadata-lookup-raw.v1" and raw["passed"] is True
    assert raw["inputs_unchanged"] is True and raw["skipped"] == raw["retries"] == 0
    assert raw["owner_qualification_claimed"] is False
    assert raw["original_rust_lookup_cases"] == CASES and raw["actual_frames_over_one_mebibyte"] == 5
    original = report["complete_model_profiles"]["original-checked"]["completion"]
    assert raw["original_selection_kinds"] == {str(i): n for i, n in enumerate(original["selection_kind_counts"])}
    assert len(raw["original_frame_bytes"]) == CASES and max(raw["original_frame_bytes"]) == 2_100_043
    assert sum(n > 1_048_576 for n in raw["original_frame_bytes"]) == 5
    assert raw["malformed_source_cases"] == 104 and raw["concurrent_calls_per_symbol"] == 256
    assert raw["out_of_range_extents_used_only_small_live_guarded_allocations"] is True
    symbols = {"f0", "codex_hia_model_metadata_lookup"}
    expected_counts = {
        "original-rust": CASES, "short-output": 64, "output-tail": 4,
        "malformed": 104 * 4, "workspace": 12, "declared-extent": 6, "concurrent": 256,
    }
    assert len(raw["symbols"]) == 2 and {row["symbol"] for row in raw["symbols"]} == symbols
    transcripts = []
    for row in raw["symbols"]:
        assert row["attempted"] == row["verified"] == expected_counts
        expected = raw_report.with_name(raw_report.stem + "-" + row["symbol"] + ".jsonl")
        assert row["transcript"]["path"] == str(expected)
        retain_identity(report, row["transcript"])
        transcripts.append(row["transcript"])
    assert sorted(raw["all_transcripts"], key=lambda row: row["path"]) == sorted(transcripts, key=lambda row: row["path"])
    assert raw["native_calls"] == raw["native_attempts_observed"] == 2 * sum(expected_counts.values())
    held = {str(path) for path in (inputs, reference, HERE / "model_metadata_lookup_raw.py",
                                  HERE / "test_automation_interval_math_abi.py",
                                  library / "model_metadata_lookup.so",
                                  library / "libcodex_hia_model_metadata_lookup.so")}
    assert set(raw["inputs"]) == held
    for row in raw["inputs"].values():
        retain_identity(report, row)
    frames = raw["source_evidence"]
    frame_directory = raw_report.with_name(raw_report.stem + "-frames")
    assert frames["complete_frame_inventory_unchanged"] is True
    assert frames["manifest"]["path"] == str(frame_directory.with_name(frame_directory.name + ".json"))
    retain_identity(report, frames["manifest"])
    frame_manifest = json.loads(Path(frames["manifest"]["path"]).read_bytes())
    assert frame_manifest["schema"] == "codex.hia.model-metadata-lookup-frames.v1"
    assert frame_manifest["complete_frames_retained"] is True and frame_manifest["files"] == frames["files"]
    assert len(frames["files"]) == frames["unique_frames"] == len({row["path"] for row in frames["files"]})
    assert frames["bytes"] == sum(row["bytes"] for row in frames["files"])
    assert {path.name for path in frame_directory.iterdir()} == {Path(row["path"]).name for row in frames["files"]}
    for row in frames["files"]:
        assert Path(row["path"]).parent == frame_directory
        assert Path(row["path"]).name == row["sha256"] + ".bin"
        retain_identity(report, row)
    report["raw_report"] = track(report, raw_report)
    report["retained_native_source_frames"] = frames
    report["retained_native_transcripts"] = transcripts
    report["native_calls"] = raw["native_calls"]
    report["native_calls_by_symbol"] = {row["symbol"]: sum(row["verified"].values()) for row in raw["symbols"]}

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
    spec = importlib.util.spec_from_file_location("model_lookup_whole_cases", FIXTURE / "cases.py")
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    inputs = work / "complete-model-lookup-input.jsonl"
    manifest = cases.write(inputs, FIXTURE / "originals/codex-rs/models-manager/models.json.txt")
    assert (manifest["cases"], manifest["candidate_objects"], manifest["bytes"], manifest["sha256"]) == (
        CASES, 21936, 44387321, INPUT_SHA256)
    assert (manifest["model_info_field_count"], manifest["config_field_count"]) == (42, 7)
    assert (manifest["frames_over_one_mib"], manifest["largest_source_frame_bytes"]) == (5, 2_100_043)
    assert manifest["largest_case_bytes"] == 11_341_022
    assert manifest["expected_results_embedded"] is False and manifest["selection_semantics_computed_by_python"] is False
    report["whole_object_input"] = track(report, inputs)
    report["whole_object_input_manifest"] = manifest
    versions = capture_dependencies(work, library, rustc, cargo, report, environment)
    reference = compile_and_execute(work, library, rustc, versions, frozen, inputs, report, environment)
    raw_report = work / "raw.json"
    command([sys.executable, "-B", HERE / "model_metadata_lookup_raw.py",
             library, inputs, reference, raw_report], work,
            "both-native-exports", report, environment, timeout=60)
    admit_raw(raw_report, library, inputs, reference, report)
    report["original_cases"] = CASES
    report["machine_code_execution"] = True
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
        schema="codex.hia.model-metadata-lookup-abi.v1", passed=False, inputs={},
        skipped=0, retries=0, original_cases=0, native_calls=0,
        original_rust_lookup_executed=False, current_default_and_native_lookup_executed=False,
        whole_models_manager_owner_qualified=False, original_full_crate_tests_executed=False,
        full_product_migration=False, machine_code_execution=False,
        semantic_reference="Complete fixed550 manager/model_info and actual ModelInfo/config; six complete source configurations, actual warnings and complete objects. No Python selection oracle.",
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
