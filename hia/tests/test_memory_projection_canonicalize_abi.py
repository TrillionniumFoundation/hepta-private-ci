#!/usr/bin/env python3
"""Admit the complete current B3 build, then exercise both canonical exports."""

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "memory_projection_canonicalize"
PROFILE = "memory-projection-canonicalize-owned-slice-extents-v1"
CURRENT_INPUTS = [
    "codex-rs/.config/nextest.toml",
    "codex-rs/Cargo.lock",
    "codex-rs/Cargo.toml",
    "codex-rs/hepta-contracts/src/receipt.rs",
    "codex-rs/hepta-kg/src/generation.rs",
    "codex-rs/hepta-memory/BUILD.bazel",
    "codex-rs/hepta-memory/Cargo.toml",
    "codex-rs/hepta-memory/src/cognitive_framed_digest_memo_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_calculation_reference.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_memo.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_memo_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_native.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_native_decode.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_native_encode.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_canonical_native_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_oracle_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "codex-rs/hepta-memory/src/cognitive_kg_store_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_retrieval_tests.rs",
    "codex-rs/hepta-memory/src/cognitive_store.rs",
    "codex-rs/hepta-memory/src/cognitive_store_tests.rs",
    "codex-rs/hepta-memory/src/framing.rs",
    "codex-rs/hepta-memory/src/lib.rs",
    "codex-rs/hepta-memory/src/local_compact_executor_tests.rs",
    "codex-rs/hepta-memory/src/memory_projection_digest.rs",
    "codex-rs/hepta-memory/src/memory_projection_digest_native.rs",
    "codex-rs/hepta-memory/src/memory_projection_digest_native_tests.rs",
    "codex-rs/hepta-types/src/identity.rs",
    "codex-rs/rust-toolchain.toml",
    "codex-rs/utils/hia-native/BUILD.bazel",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/utils/hia-native/src/memory_projection_canonicalize.rs",
    "codex-rs/utils/hia-native/src/memory_projection_digest.rs",
    "hia/author_memory_projection_canonicalize.py",
    "hia/author_memory_projection_digest.py",
    "hia/build.py",
    "hia/cargo_build.rs",
    "hia/consumer_manifest.py",
    "hia/control_candidate_digest.hepta",
    "hia/joint_module_roles.json",
    "hia/memory_projection_canonical_memo.py",
    "hia/memory_projection_canonicalize.hepta",
    "hia/memory_projection_canonicalize_reference.py",
    "hia/memory_projection_digest.hepta",
    "hia/tests/memory_projection_canonical_memo_raw.py",
    "hia/tests/memory_projection_canonicalize_raw.py",
    "hia/tests/memory_projection_digest_raw.py",
    "hia/tests/test_memory_projection_canonicalize_abi.py",
    "hia/tests/test_memory_projection_canonicalize_source.py",
    "hia/tests/test_memory_projection_digest_abi.py",
    "hia/tests/test_memory_projection_digest_source.py",
    "hia/tests/test_network_host_abi.py",
    "hia/toolchain.json",
    "justfile",
    "scripts/run-nextest.py",
    "tools/refresh_hia_union_current_bindings_v2.py",
    "codex-rs/hepta-memory/src/memory_projection_digest_memo_native.rs",
    "codex-rs/hepta-memory/src/memory_projection_digest_memo_tests.rs",
    "hia/memory_projection_digest_memo.py",
    "hia/tests/fixtures/memory_projection_digest_stateless_author_v1.py",
    "hia/tests/memory_projection_digest_memo_raw.py",
    "hia/tests/test_memory_projection_digest_memo_source.py",
    "hia/tests/fixtures/memory_projection_digest_memo_report_v1.json",
  "hia/ordered_stable_sort.py",
  "hia/knowledge_support_normalize.hepta",
]

def identity(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def track(report, path):
    row = identity(path)
    assert report["inputs"].setdefault(row["path"], row["sha256"]) == row["sha256"]
    return row


def source_rows(report, rows):
    assert CURRENT_INPUTS and type(rows) is list and len(rows) == len(CURRENT_INPUTS)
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


def run_logged(argv, directory, label, timeout):
    stdout = directory / (label + ".stdout.log")
    stderr = directory / (label + ".stderr.log")
    try:
        result = subprocess.run(argv, cwd=directory, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        stdout.write_bytes(error.stdout or b"")
        stderr.write_bytes(error.stderr or b"")
        raise
    stdout.write_bytes(result.stdout)
    stderr.write_bytes(result.stderr)
    return result


def corpus_module():
    spec = importlib.util.spec_from_file_location("canonical_gate_corpus", HERE / "memory_projection_canonicalize_raw.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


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
    report = {"schema": "codex.hia.memory-projection-canonicalize-abi.v2", "passed": False,
              "inputs": {}, "native_calls": 0, "symbols": [], "skipped": 0, "retries": 0,
              "original_rust_executed": False, "whole_consumer_qualified": False, "full_product_migration": False}
    started = time.monotonic()
    try:
        sys.path.insert(0, str(HERE))
        from test_network_host_abi import native_inputs
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
        contract_path = ROOT / "hia/memory_projection_canonicalize.buffer_contract.json"
        track(report, contract_path)
        contract = json.loads(contract_path.read_bytes())
        assert contract["schema"] == "codex.hia.memory-projection-canonicalize.buffer-contract.v1"
        assert contract["module"] == MODULE and contract["memory_profile"] == PROFILE
        source_rows(report, contract["qualification_inputs"])
        source = track(report, ROOT / "hia/memory_projection_canonicalize.hepta")
        assert (contract["source_bytes"], contract["source_sha256"], contract["source_git_blob"]) == (source["bytes"], source["sha256"], source["git_blob"])
        assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
        assert contract["generic_borrowed_buffer_capacity"] == 1_048_576
        assert contract["source_header_bytes"] == contract["output_bytes"] == 64
        assert contract["workspace_base_bytes"] == 640 and contract["workspace_bytes_per_occurrence"] == 184
        assert contract["artificial_occurrence_limit"] is None
        assert contract["maximum_source_bytes"] == (1 << 61) - 4096
        assert contract["historical_qualification_transferred"] is False
        assert contract["original_sql_population_bounds"] == {"nodes": 10_000, "edges": 50_000}
        scope = contract["raw_abi_scope"]
        assert scope["symbols"] == ["f0", "codex_hia_memory_projection_canonicalize"]
        assert type(scope["per_symbol_timeout_seconds"]) is int and scope["per_symbol_timeout_seconds"] == 60
        assert scope["original_rust_executed"] is False
        build = json.loads((library / "build.json").read_bytes())
        assert MODULE in build["modules"] and MODULE in build["toolchain"]["modules"]
        assert build["toolchain"]["memory_profiles"][MODULE] == PROFILE
        assert build["toolchain"]["borrowed_buffer_capacity"] == 1_048_576
        assert build["modules"][MODULE]["memory_profile"] == PROFILE
        check = run_logged([sys.executable, "-I", "-B", str(HERE / "test_memory_projection_canonicalize_source.py")], directory, "source-admission", 60)
        assert check.returncode == 0, check.stderr[-4096:]
        assert re.findall(rb"Ran ([0-9]+) tests? in ", check.stderr) == [b"5"] and b"OK" in check.stderr
        report["source_admission"] = {"tests": 5, "native_calls": 0, "original_rust_executed": False,
                                      "stdout": identity(directory / "source-admission.stdout.log"),
                                      "stderr": identity(directory / "source-admission.stderr.log")}
        raw_module = corpus_module()
        plan = raw_module.census()
        assert plan["native_executed"] is False and plan["original_rust_executed"] is False
        expected = plan["planned_native_calls"]
        assert expected == raw_module.EXPECTED == scope["case_groups"]
        assert all(type(value) is int and value > 0 for value in expected.values())
        total = sum(expected.values())
        assert type(plan["planned_native_call_total"]) is int and plan["planned_native_call_total"] == total
        raw_script = HERE / "memory_projection_canonicalize_raw.py"
        (directory / "corpus-plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
        report["corpus"] = identity(directory / "corpus-plan.json")
        for filename, symbol in ((MODULE + ".so", "f0"), ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
            path = library / filename
            track(report, path)
            raw_report = directory / (symbol + ".json")
            completed = run_logged([sys.executable, "-I", "-S", "-B", str(raw_script), "--library", str(path), "--symbol", symbol,
                                    "--source", source["path"], "--report", str(raw_report)], directory, symbol, 60)
            assert completed.returncode == 0, completed.stderr[-4096:]
            raw = json.loads(raw_report.read_bytes())
            assert raw["schema"] == "codex.hia.memory-projection-canonicalize-raw.v1"
            assert raw["passed"] is True and raw["inputs_unchanged"] is True and raw["symbol"] == symbol
            assert raw["corpus"] == plan
            for key in ("native_calls", "native_attempts_observed"):
                assert type(raw[key]) is int and raw[key] == total
            for key in ("skipped", "retries"):
                assert type(raw[key]) is int and raw[key] == 0
            for key in ("original_rust_executed", "whole_consumer_qualified", "full_product_migration"):
                assert raw[key] is False
            for key in ("attempted", "verified"):
                assert type(raw[key]) is dict and set(raw[key]) == set(expected)
                assert all(type(value) is int and value == expected[group] for group, value in raw[key].items())
            checks = raw["checks"]
            assert type(checks) is list and len(checks) == total
            assert all(type(row) is dict and set(row) == {"group", "case", "returned", "source_bytes", "source_sha256", "output_sha256", "workspace_sha256", "elapsed_seconds"}
                       and type(row["returned"]) is int and row["returned"] in (64, 0xFFFFFFFF, 0xFFFFFFFE)
                       and type(row["source_bytes"]) is int and row["source_bytes"] >= 0
                       and type(row["elapsed_seconds"]) in (int, float) and math.isfinite(row["elapsed_seconds"])
                       and row["elapsed_seconds"] >= 0 for row in checks)
            assert dict(Counter(row["group"] for row in checks)) == expected
            assert len({(row["group"], row["case"]) for row in checks}) == total
            assert raw["inputs"] == [raw_module.file_identity(p) for p in (path, Path(source["path"]), raw_script, raw_module.ORACLE_PATH)]
            assert all(type(value) is int and value > 0 for value in raw["observed_buffer_maxima"])
            assert raw["observed_buffer_maxima"][0] > 1_048_576 and raw["observed_buffer_maxima"][2] > 1_048_576
            report["native_calls"] += raw["native_calls"]
            report["symbols"].append({"symbol": symbol, "report": identity(raw_report), "native_calls": raw["native_calls"],
                                      "stdout": identity(directory / (symbol + ".stdout.log")), "stderr": identity(directory / (symbol + ".stderr.log"))})
        assert report["native_calls"] == 2 * total
        report["stateless_native_calls"] = report["native_calls"]
        private = contract["private_memo"]
        assert private["schema"] == "codex.hia.canonical-memo.private-state.v1"
        assert private["performance_qualified"] is False
        assert private["historical_qualification_transferred"] is False
        for key, expected_value in {
            "maximum_key_bytes": 16384, "maximum_entries": 131072,
            "maximum_retained_key_and_inline_bytes": 50331648,
            "inline_entry_bytes": 56, "maximum_graph_workspace_prefix": 16777216,
            "maximum_reserved_workspace_bytes": 74989696, "rust_new_test_methods": 8,
        }.items():
            assert type(private[key]) is int and private[key] == expected_value
        assert (private["graph_magic_ascii"], private["control_magic_ascii"],
                private["state_magic_ascii"]) == ("HKGCAC01", "HKGMAN01", "HKGMEM01")
        memo_scope = private["raw_abi_scope"]
        assert memo_scope["symbols"] == scope["symbols"]
        assert type(memo_scope["child_cpu_seconds"]) is int and memo_scope["child_cpu_seconds"] == 55
        assert type(memo_scope["per_symbol_timeout_seconds"]) is int
        memo_script = ROOT / "hia/tests/memory_projection_canonical_memo_raw.py"
        track(report, memo_script)
        assert memo_scope["per_symbol_timeout_seconds"] == 60
        assert type(memo_scope["case_groups"]) is dict
        assert all(type(count) is int and count > 0 for count in memo_scope["case_groups"].values())
        assert memo_scope["case_groups"] == {
            "original_cold": 138, "original_warm": 138,
            "bounded_graph": 24, "key_extent_graph": 10, "concurrent_graph": 32,
            "initialize": 7, "destroy": 7, "destroy_twice_rejection": 7,
            "header_rejection": 12, "active_initialize_rejection": 1,
            "unknown_action_rejection": 1,
        }
        memo_total = sum(memo_scope["case_groups"].values())
        assert memo_total == 377
        report["memo_symbols"] = []
        report["memo_native_calls"] = 0
        for filename, symbol in ((MODULE + ".so", "f0"), ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
            path = library / filename
            memo_report = directory / ("memo-" + symbol + ".json")
            completed = run_logged([sys.executable, "-I", "-S", "-B", str(memo_script),
                                    "--repo", str(ROOT), "--library", str(path), "--symbol", symbol,
                                    "--report", str(memo_report)], directory, "memo-" + symbol, 60)
            assert completed.returncode == 0, completed.stderr[-4096:]
            memo = json.loads(memo_report.read_bytes())
            assert memo["schema"] == "codex.hia.canonical-memo.raw.v1"
            assert memo["passed"] is True and memo["inputs_unchanged"] is True
            assert memo["symbol"] == symbol and memo["rust_executed"] is False
            assert memo["capacity_qualified"] is False
            for key in ("native_calls", "native_attempts_observed"):
                assert type(memo[key]) is int and memo[key] == memo_total
            for key in ("skipped", "retries"):
                assert type(memo[key]) is int and memo[key] == 0
            assert type(memo["case_groups"]) is dict
            assert all(type(count) is int and count > 0 for count in memo["case_groups"].values())
            assert memo["case_groups"] == memo_scope["case_groups"]
            assert type(memo["verified"]) is dict and set(memo["verified"]) == set(memo_scope["case_groups"])
            assert all(type(number) is int and number == memo_scope["case_groups"][key]
                       for key, number in memo["verified"].items())
            checks = memo["checks"]
            assert type(checks) is list and len(checks) == memo_total
            assert all(type(row) is dict and set(row) == {
                           "name", "context", "group", "returned", "source_bytes", "source_sha256",
                           "output_sha256", "workspace_bytes", "unchanged_on_rejection", "elapsed_seconds"}
                       and type(row["context"]) is int and 0 <= row["context"] < 7
                       and type(row["returned"]) is int and row["returned"] in (64, 0xFFFFFFFF)
                       and type(row["name"]) is str and type(row["group"]) is str
                       and type(row["source_bytes"]) is int and row["source_bytes"] >= 64
                       and type(row["workspace_bytes"]) is int and 0 < row["workspace_bytes"] <= 74989696
                       and row["unchanged_on_rejection"] is (row["returned"] == 0xFFFFFFFF)
                       and type(row["elapsed_seconds"]) in (int, float)
                       and math.isfinite(row["elapsed_seconds"]) and row["elapsed_seconds"] >= 0
                       and all(type(row[key]) is str and re.fullmatch("[0-9a-f]{64}", row[key])
                               for key in ("source_sha256", "output_sha256"))
                       for row in checks)
            assert len({(row["context"], row["name"]) for row in checks}) == memo_total
            assert dict(Counter(row["group"] for row in checks)) == memo_scope["case_groups"]
            assert memo["inputs"] == [raw_module.file_identity(p) for p in
                                      (path, Path(source["path"]), memo_script, raw_script, raw_module.ORACLE_PATH)]
            assert type(memo["contexts"]) is list and len(memo["contexts"]) == 7
            for context in memo["contexts"]:
                for key in ("entries", "retained_bytes", "hits", "misses", "oversized"):
                    assert type(context[key]) is int and context[key] >= 0
                assert context["entries"] <= 131072 and context["retained_bytes"] <= 50331648
                for key in ("complete_keys_sha256", "complete_descriptors_sha256"):
                    assert type(context[key]) is str and re.fullmatch("[0-9a-f]{64}", context[key])
            assert memo["contexts"][0]["entries"] == 131072
            assert memo["contexts"][0]["hits"] > 0 and memo["contexts"][0]["misses"] > 0
            assert memo["contexts"][0]["oversized"] > 0
            report["memo_native_calls"] += memo["native_calls"]
            report["memo_symbols"].append({"symbol": symbol, "report": identity(memo_report),
                                          "native_calls": memo["native_calls"],
                                          "stdout": identity(directory / ("memo-" + symbol + ".stdout.log")),
                                          "stderr": identity(directory / ("memo-" + symbol + ".stderr.log"))})
        assert report["memo_native_calls"] == 2 * memo_total
        report["native_calls"] += report["memo_native_calls"]
        assert report["native_calls"] == 2 * (total + memo_total)
        report["passed"] = True
    except BaseException as error:
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        try:
            report["inputs_unchanged"] = all(identity(Path(path))["sha256"] == digest for path, digest in report["inputs"].items())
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
