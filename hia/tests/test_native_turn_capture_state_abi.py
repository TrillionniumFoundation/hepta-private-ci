#!/usr/bin/env python3
"""Verify both real Worker capture exports against their complete state contract."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "native_turn_capture_state"
PROFILE = "worker-capture-state-owned-slice-extents-v1"
CURRENT_INPUTS = (
    "hia/native_turn_capture_state.hepta",
    "hia/native_turn_capture_state.buffer_contract.json",
    "hia/tests/native_turn_capture_state_raw.py",
    "hia/tests/test_native_turn_capture_state_abi.py",
    "hia/toolchain.json",
    "hia/joint_module_roles.json",
    "hia/build.py",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/utils/hia-native/src/native_turn_capture_state.rs",
    "codex-rs/hepta-infer-worker-host/Cargo.toml",
    "codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs",
    "codex-rs/hepta-infer-worker-host/src/native_turn_capture_state.rs",
    "codex-rs/hepta-infer-worker-host/src/native_turn_capture_state_rust.rs",
    "codex-rs/hepta-infer-worker-host/src/native_turn_capture_tests.rs",
)


def identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not sys.flags.optimize
    library = args.library_dir.resolve(strict=True)
    report_path = args.report.resolve()
    directory = report_path.with_suffix(".artifacts")
    assert not report_path.exists() and not directory.exists()
    assert directory != ROOT and ROOT not in directory.parents
    directory.mkdir(parents=True, mode=0o700)
    report = {
        "schema": "codex.hia.native-turn-capture-state-abi.v1",
        "passed": False, "inputs": {}, "native_calls": 0, "symbols": [],
        "skipped": 0, "retries": 0,
        "original_rust_executed": False, "whole_worker_owner_qualified": False,
        "full_product_migration": False,
    }
    started = time.monotonic()
    try:
        from test_network_host_abi import native_inputs
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        for relative in CURRENT_INPUTS:
            row = identity(ROOT / relative)
            assert report["inputs"].setdefault(row["path"], row["sha256"]) == row["sha256"]
        contract = json.loads((ROOT / "hia/native_turn_capture_state.buffer_contract.json").read_bytes())
        source = identity(ROOT / "hia/native_turn_capture_state.hepta")
        assert contract["schema"] == "codex.hia.native-turn-capture-state-buffer-contract.v1"
        assert contract["source_sha256"] == source["sha256"]
        assert contract["source_bytes"] == source["bytes"]
        assert contract["memory_profile"] == PROFILE
        assert (contract["response_bytes"], contract["workspace_bytes"]) == (64, 65_600)
        build = json.loads((library / "build.json").read_bytes())
        assert build["modules"][MODULE]["memory_profile"] == PROFILE
        assert build["toolchain"]["borrowed_buffer_capacity"] == 1_048_576
        assert build["toolchain"]["memory_profiles"][MODULE] == PROFILE
        raw_script = HERE / "native_turn_capture_state_raw.py"
        for name, symbol in ((MODULE + ".so", "f0"),
                             ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
            path = library / name
            row = identity(path)
            assert report["inputs"].setdefault(row["path"], row["sha256"]) == row["sha256"]
            raw_report = directory / (symbol + ".json")
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(raw_script),
                 "--library", str(path), "--symbol", symbol, "--report", str(raw_report)],
                cwd=directory, capture_output=True, timeout=60)
            (directory / (symbol + ".stdout.log")).write_bytes(completed.stdout)
            (directory / (symbol + ".stderr.log")).write_bytes(completed.stderr)
            assert completed.returncode == 0, completed.stderr[-4096:]
            raw = json.loads(raw_report.read_bytes())
            assert raw["schema"] == "codex.hia.native-turn-capture-state-raw.v1"
            assert raw["passed"] is True and raw["inputs_unchanged"] is True
            assert raw["symbol"] == symbol and raw["library_sha256"] == row["sha256"]
            assert type(raw["native_calls"]) is int and raw["native_calls"] == 18_259
            assert type(raw["skipped"]) is int and raw["skipped"] == 0
            assert type(raw["retries"]) is int and raw["retries"] == 0
            assert len(raw["sessions"]) == 32 and sum(s["steps"] for s in raw["sessions"]) == 8_000
            assert all(c["passed"] is True for c in raw["checks"]) and len(raw["checks"]) == 4
            report["native_calls"] += raw["native_calls"]
            report["symbols"].append({"symbol": symbol, "report": identity(raw_report),
                                      "native_calls": raw["native_calls"]})
        assert report["native_calls"] == 36_518
        report["passed"] = True
    except BaseException as error:
        report.update(passed=False, error=type(error).__name__ + ": " + str(error))
    finally:
        report["inputs_unchanged"] = all(
            identity(Path(path))["sha256"] == digest for path, digest in report["inputs"].items())
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        print(json.dumps({"passed": report["passed"], "report": str(report_path)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
