#!/usr/bin/env python3
"""Qualify both projection-digest exports from the complete current native build."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "memory_projection_digest"
CURRENT_INPUTS = [
  "codex-rs/.config/nextest.toml",
  "codex-rs/Cargo.lock",
  "codex-rs/Cargo.toml",
  "codex-rs/hepta-contracts/src/receipt.rs",
  "codex-rs/hepta-memory/BUILD.bazel",
  "codex-rs/hepta-memory/Cargo.toml",
  "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_calculation_reference.rs",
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
  "codex-rs/hepta-neuron/BUILD.bazel",
  "codex-rs/hepta-neuron/Cargo.toml",
  "codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs",
  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_evidence.rs",
  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs",
  "codex-rs/hepta-neuron/src/phase_belief_cell.rs",
  "codex-rs/hepta-neuron/src/phase_belief_clone.rs",
  "codex-rs/hepta-neuron/src/phase_belief_forecast.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native_test_calls.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native_tests.rs",
  "codex-rs/rust-toolchain.toml",
  "codex-rs/utils/hia-native/BUILD.bazel",
  "codex-rs/utils/hia-native/Cargo.toml",
  "codex-rs/utils/hia-native/build.rs",
  "codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv",
  "codex-rs/utils/hia-native/src/borrowed.rs",
  "codex-rs/utils/hia-native/src/lib.rs",
  "codex-rs/utils/hia-native/src/memory_projection_digest.rs",
  "codex-rs/utils/hia-native/src/neuron_phase_belief.rs",
  "codex-rs/utils/hia-native/src/neuron_phase_belief_tests.rs",
  "hia/author_memory_projection_digest.py",
  "hia/build.py",
  "hia/cargo_build.rs",
  "hia/consumer_manifest.py",
  "hia/control_candidate_digest.hepta",
  "hia/joint_module_roles.json",
  "hia/memory_projection_canonicalize.hepta",
  "hia/memory_projection_digest.hepta",
  "hia/memory_projection_digest_composition.json",
  "hia/memory_projection_digest_composition.py",
  "hia/neuron_phase_belief.hepta",
  "hia/tests/memory_projection_digest_raw.py",
  "hia/tests/test_memory_projection_digest_abi.py",
  "hia/tests/test_memory_projection_digest_composition.py",
  "hia/tests/test_memory_projection_digest_source.py",
  "hia/tests/test_network_host_abi.py",
  "hia/tests/test_neuron_phase_belief_registration.py",
  "hia/toolchain.json",
  "justfile",
  "scripts/run-nextest.py"
]


def identity(path):
    content = path.read_bytes()
    return {
        "path": str(path), "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest(),
    }


def track(report, path):
    row = identity(path)
    assert report["inputs"].setdefault(row["path"], row["sha256"]) == row["sha256"]
    return row


def source_rows(report, rows):
    revision_path = ROOT / "hia/gaussian_cfg_source_revision.py"
    track(report, revision_path)
    track(report, revision_path.with_suffix(".json"))
    spec = importlib.util.spec_from_file_location("memory_abi_cfg_revision", revision_path)
    assert spec is not None and spec.loader is not None
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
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
        raw = path.read_bytes()
        assert revision.identity(raw) == {
            key: actual[key] for key in ("bytes", "sha256", "git_blob")}
        previous = revision.identity(revision.project(expected["path"], raw))
        assert all(previous[key] == expected[key] for key in ("bytes", "sha256", "git_blob")), relative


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
    path = HERE / "memory_projection_digest_raw.py"
    spec = importlib.util.spec_from_file_location("projection_digest_gate_corpus", path)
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
    report = {
        "schema": "codex.hia.memory-projection-digest-abi.v1",
        "passed": False, "inputs": {}, "native_calls": 0, "symbols": [],
        "skipped": 0, "retries": 0, "original_rust_executed": False,
        "whole_consumer_qualified": False, "full_product_migration": False,
    }
    started = time.monotonic()
    try:
        sys.path.insert(0, str(HERE))
        from test_network_host_abi import native_inputs
        native_inputs(library / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        contract_path = ROOT / "hia/memory_projection_digest.buffer_contract.json"
        track(report, contract_path)
        contract = json.loads(contract_path.read_bytes())
        assert contract["schema"] == "codex.hia.memory-projection-digest.buffer-contract.v1"
        assert contract["module"] == MODULE
        source_rows(report, contract["qualification_inputs"])
        source = track(report, ROOT / "hia/memory_projection_digest.hepta")
        assert (contract["source_bytes"], contract["source_sha256"], contract["source_git_blob"]) == (
            source["bytes"], source["sha256"], source["git_blob"])
        assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
        assert contract["generic_borrowed_buffer_capacity"] == 1_048_576
        assert contract["source_header_bytes"] == 64
        assert contract["output_bytes"] == 160
        assert contract["workspace_required_bytes"] == 608
        assert contract["maximum_source_bytes"] == 1_048_576
        assert contract["per_call_only"] is True
        assert contract["artificial_business_count_limit"] is None
        assert contract["original_owner_population_bounds"] == {"heads": 10_000, "nodes": 10_000, "edges": 50_000}
        assert contract["historical_qualification_transferred"] is False
        scope = contract["raw_abi_scope"]
        assert scope["symbols"] == ["f0", "codex_hia_memory_projection_digest"]
        assert type(scope["per_symbol_timeout_seconds"]) is int and scope["per_symbol_timeout_seconds"] == 60
        assert scope["original_rust_executed"] is False
        build = json.loads((library / "build.json").read_bytes())
        assert MODULE in build["modules"] and MODULE in build["toolchain"]["modules"]
        assert build["toolchain"]["borrowed_buffer_capacity"] == 1_048_576
        assert MODULE not in build["toolchain"]["memory_profiles"]

        check = run_logged(
            [sys.executable, "-I", "-B", str(HERE / "test_memory_projection_digest_source.py")],
            directory, "source-admission", 60)
        assert check.returncode == 0, check.stderr[-4096:]
        counts = re.findall(rb"Ran ([0-9]+) tests? in ", check.stderr)
        assert counts == [b"5"] and b"OK" in check.stderr
        report["source_admission"] = {
            "tests": 5, "native_calls": 0, "original_rust_executed": False,
            "stdout": identity(directory / "source-admission.stdout.log"),
            "stderr": identity(directory / "source-admission.stderr.log"),
        }
        composition_check = run_logged(
            [sys.executable, "-I", "-B", str(HERE / "test_memory_projection_digest_composition.py")],
            directory, "composition-admission", 60)
        assert composition_check.returncode == 0, composition_check.stderr[-4096:]
        composition_counts = re.findall(rb"Ran ([0-9]+) tests? in ", composition_check.stderr)
        assert composition_counts == [b"8"] and b"OK" in composition_check.stderr
        report["composition_admission"] = {
            "tests": 8, "native_calls": 0, "original_rust_executed": False,
            "original_189_qualification_transferred": False,
            "canonical_190_independent_qualification_required": True,
            "stdout": identity(directory / "composition-admission.stdout.log"),
            "stderr": identity(directory / "composition-admission.stderr.log"),
        }
        raw_module = corpus_module()
        plan = raw_module.census()
        assert plan["native_executed"] is False
        assert plan["success_cases"] == scope["success_case_groups"] == raw_module.SUCCESS_CASES
        assert scope["negative_native_calls"] == raw_module.NEGATIVE_CALLS
        expected = plan["planned_native_calls"]
        assert set(expected) == set(scope["success_case_groups"]) | set(scope["negative_native_calls"])
        assert all(type(count) is int and count > 0 for count in expected.values())
        expected_total = sum(expected.values())
        assert type(plan["planned_native_call_total"]) is int and expected_total == plan["planned_native_call_total"]
        plan_path = directory / "corpus-plan.json"
        plan_path.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
        report["corpus"] = identity(plan_path)
        raw_script = HERE / "memory_projection_digest_raw.py"
        for filename, symbol in (
            (MODULE + ".so", "f0"),
            ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE),
        ):
            path = library / filename
            library_row = track(report, path)
            raw_report = directory / (symbol + ".json")
            completed = run_logged(
                [sys.executable, "-I", "-S", "-B", str(raw_script),
                 "--library", str(path), "--symbol", symbol, "--source", source["path"],
                 "--report", str(raw_report)], directory, symbol, 60)
            assert completed.returncode == 0, completed.stderr[-4096:]
            raw = json.loads(raw_report.read_bytes())
            assert raw["schema"] == "codex.hia.memory-projection-digest-raw.v1"
            assert raw["passed"] is True and raw["inputs_unchanged"] is True
            assert raw["symbol"] == symbol and raw["library_sha256"] == library_row["sha256"]
            assert raw["source_sha256"] == source["sha256"]
            assert raw["corpus"] == plan
            for key in ("native_calls", "native_attempts_observed"):
                assert type(raw[key]) is int and raw[key] == expected_total
            for key in ("skipped", "retries"):
                assert type(raw[key]) is int and raw[key] == 0
            for key in ("original_rust_executed", "whole_consumer_qualified", "full_product_migration"):
                assert raw[key] is False
            for key in ("attempted", "verified"):
                assert type(raw[key]) is dict and set(raw[key]) == set(expected)
                assert all(type(count) is int and count == expected[group]
                           for group, count in raw[key].items())
            assert type(raw["success_cases"]) is dict and set(raw["success_cases"]) == set(scope["success_case_groups"])
            assert all(type(count) is int and count == scope["success_case_groups"][group]
                       for group, count in raw["success_cases"].items())
            checks = raw["checks"]
            assert type(checks) is list and len(checks) == len(expected)
            assert all(type(check) is dict and set(check) == {"group", "native_calls", "passed"}
                       and type(check["native_calls"]) is int and check["passed"] is True
                       for check in checks)
            assert {check["group"]: check["native_calls"] for check in checks} == expected
            assert raw["observed_buffer_maxima"] == [1_048_577, 1_048_577, 1_048_577]
            raw_inputs = [identity(path), identity(Path(source["path"])), identity(raw_script)]
            assert raw["inputs"] == [{key: value for key, value in row.items() if key != "git_blob"}
                                     for row in raw_inputs]
            report["native_calls"] += raw["native_calls"]
            report["symbols"].append({
                "symbol": symbol, "report": identity(raw_report), "native_calls": raw["native_calls"],
                "stdout": identity(directory / (symbol + ".stdout.log")),
                "stderr": identity(directory / (symbol + ".stderr.log")),
            })
        assert report["native_calls"] == 2 * expected_total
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
