#!/usr/bin/env python3
"""Verify both complete support-normalization exports from the current full build."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "knowledge_support_normalize"
PROFILE = "knowledge-support-normalize-owned-slice-extents-v1"
EXPECTED = {
    "frozen_triples": 2662, "stable_merge": 48, "permutations": 512,
    "lexical_signed": 6, "error_priority": 10, "complete_extents": 12,
    "over_limit": 20, "frame_extents": 644, "header_shape": 28,
    "row_shape": 38, "workspace_extent": 12, "output_capacity": 75,
    "semantic_after_capacity": 2, "concurrent": 512,
}
FROZEN_ORIGINALS = {
    "codex-rs/hepta-kg/src/generation_tests.rs": "a93a214b7c8fb8ef1aaaa47b516cdd4c7607d89e",
    "codex-rs/hepta-kg/src/generation_support_order_tests.rs": "4661f2516c0d2477c4cf23fef697d2122fdea08b"
}
CURRENT_INPUTS = (
    "hia/knowledge_support_normalize.hepta",
    "hia/tests/knowledge_support_normalize_raw.py",
    "hia/tests/test_knowledge_support_normalize_abi.py",
    "hia/tests/test_knowledge_support_normalize_profile.py",
    "hia/toolchain.json",
    "hia/joint_module_roles.json",
    "hia/build.py",
    "hia/cargo_build.rs",
    "hia/consumer_manifest.py",
    "hia/tests/test_network_host_abi.py",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/utils/hia-native/src/knowledge_support_normalize.rs",
    "codex-rs/hepta-kg/Cargo.toml",
    "codex-rs/hepta-kg/src/generation.rs",
    "codex-rs/hepta-kg/src/support_normalization_native.rs",
    "codex-rs/hepta-kg/src/support_normalization_native_tests.rs",
    "codex-rs/hepta-kg/src/generation_tests.rs",
    "codex-rs/hepta-kg/src/generation_support_order_tests.rs",
    "codex-rs/hepta-types/src/identity.rs",
    "codex-rs/hepta-types/src/digest.rs",
    "codex-rs/hepta-memory/Cargo.toml",
    "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "codex-rs/hepta-memory/src/cognitive_store.rs",
    "hia/ordered_stable_sort.py",
    "hia/tests/fixtures/memory_projection_digest_stateless_author_v1.py",
)


def identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def track(report, path):
    row = identity(path)
    assert report["inputs"].setdefault(row["path"], row["sha256"]) == row["sha256"]
    return row


def source_rows(report, rows):
    assert type(rows) is list and len(rows) == len(CURRENT_INPUTS)
    assert all(type(row) is dict and set(row) == {"path", "bytes", "sha256", "git_blob"}
               and type(row["bytes"]) is int and row["bytes"] >= 0 for row in rows)
    assert {row["path"] for row in rows} == set(CURRENT_INPUTS)
    for expected in rows:
        relative = Path(expected["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        path = (ROOT / relative).resolve(strict=True)
        assert path.is_relative_to(ROOT)
        actual = track(report, path)
        assert all(actual[key] == expected[key] for key in ("bytes", "sha256", "git_blob")), relative


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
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
        "schema": "codex.hia.knowledge-support-normalize-abi.v1",
        "passed": False, "inputs": {}, "native_calls": 0, "symbols": [],
        "skipped": 0, "retries": 0, "original_rust_executed": False,
        "whole_consumer_qualified": False, "full_product_migration": False,
    }
    started = time.monotonic()
    try:
        from test_network_host_abi import native_inputs
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        contract_path = ROOT / "hia/knowledge_support_normalize.buffer_contract.json"
        track(report, contract_path)
        contract = json.loads(contract_path.read_bytes())
        assert contract["schema"] == "codex.hia.knowledge-support-normalize-buffer-contract.v1"
        source_rows(report, contract["qualification_inputs"])
        source = track(report, ROOT / "hia/knowledge_support_normalize.hepta")
        assert (contract["source_bytes"], contract["source_sha256"], contract["source_git_blob"]) == (
            source["bytes"], source["sha256"], source["git_blob"])
        assert contract["memory_profile"] == PROFILE
        assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
        assert contract["maximum_rows"] == 50_000
        assert contract["extents"] == {
            "source_header_bytes": 64, "source_row_bytes": 256,
            "source_maximum_bytes": 12_800_064,
            "output_header_bytes": 64, "output_index_bytes": 8,
            "output_required_maximum_bytes": 400_064,
            "workspace_bytes_per_row": 16, "workspace_maximum_bytes": 800_000,
        }
        frozen = contract["frozen_unchanged_sources"]
        assert type(frozen) is list and len(frozen) == len(FROZEN_ORIGINALS)
        assert all(type(row) is dict and set(row) == {"path", "bytes", "sha256", "git_blob"}
                   and type(row["bytes"]) is int for row in frozen)
        assert {row["path"] for row in frozen} == set(FROZEN_ORIGINALS)
        for row in frozen:
            assert row["git_blob"] == FROZEN_ORIGINALS[row["path"]]
            actual = track(report, ROOT / row["path"])
            assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        build = json.loads((library / "build.json").read_bytes())
        assert build["modules"][MODULE]["memory_profile"] == PROFILE
        assert build["toolchain"]["memory_profiles"][MODULE] == PROFILE
        assert build["toolchain"]["borrowed_buffer_capacity"] == 1_048_576
        raw_script = HERE / "knowledge_support_normalize_raw.py"
        for filename, symbol in ((MODULE + ".so", "f0"),
                                 ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
            path = library / filename
            row = track(report, path)
            raw_report = directory / (symbol + ".json")
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(raw_script),
                 "--library", str(path), "--symbol", symbol, "--source", source["path"],
                 "--report", str(raw_report)],
                cwd=directory, capture_output=True, timeout=60)
            (directory / (symbol + ".stdout.log")).write_bytes(completed.stdout)
            (directory / (symbol + ".stderr.log")).write_bytes(completed.stderr)
            assert completed.returncode == 0, completed.stderr[-4096:]
            raw = json.loads(raw_report.read_bytes())
            assert raw["schema"] == "codex.hia.knowledge-support-normalize-raw.v1"
            assert raw["passed"] is True and raw["inputs_unchanged"] is True
            assert raw["symbol"] == symbol and raw["library_sha256"] == row["sha256"]
            assert raw["source_sha256"] == source["sha256"]
            assert type(raw["native_calls"]) is int and raw["native_calls"] == 4581
            assert type(raw["native_attempts_observed"]) is int and raw["native_attempts_observed"] == 4581
            assert type(raw["skipped"]) is int and raw["skipped"] == 0
            assert type(raw["retries"]) is int and raw["retries"] == 0
            for key in ("attempted", "verified"):
                assert type(raw[key]) is dict and set(raw[key]) == set(EXPECTED)
                assert all(type(count) is int and count == EXPECTED[group]
                           for group, count in raw[key].items())
            checks = raw["checks"]
            assert type(checks) is list and len(checks) == len(EXPECTED)
            assert all(type(check) is dict and set(check) == {"group", "native_calls", "passed"}
                       and check["passed"] is True and type(check["native_calls"]) is int
                       for check in checks)
            assert {check["group"]: check["native_calls"] for check in checks} == EXPECTED
            assert raw["observed_buffer_maxima"] == [12_800_065, 400_064, 800_000]
            expected_raw_inputs = [identity(path), identity(Path(source["path"])), identity(raw_script)]
            assert raw["inputs"] == [{key: value for key, value in item.items() if key != "git_blob"}
                                     for item in expected_raw_inputs]
            report["native_calls"] += raw["native_calls"]
            report["symbols"].append({"symbol": symbol, "report": identity(raw_report),
                                      "native_calls": raw["native_calls"]})
        assert report["native_calls"] == 9162
        report["passed"] = True
    except BaseException as error:
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        try:
            report["inputs_unchanged"] = all(
                identity(Path(path))["sha256"] == digest for path, digest in report["inputs"].items())
        except BaseException as error:
            report.update(inputs_unchanged=False, input_recheck_error=f"{type(error).__name__}: {error}")
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
