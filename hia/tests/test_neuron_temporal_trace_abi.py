#!/usr/bin/env python3
"""Complete frozen/current temporal owners and both actual native ABI entries."""
import argparse
import json
from pathlib import Path
import sys
import time

from neuron_temporal_trace_cases import cases
from neuron_temporal_trace_codec import write_scenarios
from neuron_temporal_trace_execution import LIMITS, command, identity, track, unchanged
from neuron_temporal_trace_oracle import FIXTURE, ROOT, compile_versions, equal_files
from neuron_temporal_trace_raw import original_results
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
CURRENT_PATHS = (
    "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
    "codex-rs/hepta-types/Cargo.toml", "codex-rs/hepta-types/src/lib.rs",
    "codex-rs/hepta-cognitive-types/Cargo.toml", "codex-rs/hepta-cognitive-types/src/lib.rs",
    "codex-rs/hepta-infer-core/Cargo.toml", "codex-rs/hepta-infer-core/src/lib.rs",
    "codex-rs/hepta-neuron/Cargo.toml", "codex-rs/hepta-neuron/BUILD.bazel",
    "codex-rs/hepta-neuron/src/lib.rs", "codex-rs/hepta-neuron/src/temporal_trace.rs",
    "codex-rs/hepta-neuron/src/temporal_trace_tests.rs",
    "codex-rs/hepta-neuron/src/temporal_trace_native.rs",
    "codex-rs/hepta-neuron/src/temporal_trace_native_tests.rs",
    "codex-rs/utils/hia-native/Cargo.toml", "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/src/neuron_temporal_trace.rs",
    "hia/toolchain.json", "hia/joint_module_roles.json", "hia/validate.py", "hia/BUILD.bazel",
    "hia/tests/test_neuron_temporal_trace_abi.py",
    "hia/tests/neuron_temporal_trace_oracle.py", "hia/tests/neuron_temporal_trace_execution.py",
    "hia/tests/neuron_temporal_trace_dependencies.py",
    "hia/tests/neuron_temporal_trace_driver.rs.txt", "hia/tests/neuron_temporal_trace_root.rs.txt",
    "hia/tests/neuron_temporal_trace_main.rs.txt", "hia/tests/neuron_temporal_trace_cases.py",
    "hia/tests/neuron_temporal_trace_codec.py", "hia/tests/neuron_temporal_trace_raw.py",
    "hia/tests/test_automation_interval_math_abi.py",
    "hia/tests/automation_interval_math_oracle.py",
    "hia/tests/automation_interval_math_cases.py", "hia/tests/test_network_host_abi.py",
)


def admit_sources(directory, build_profile, report):
    hia = HERE.parent
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "neuron_temporal_trace" in build["modules"]
    path = hia / "neuron_temporal_trace.buffer_contract.json"
    contract = json.loads(path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-temporal-trace-buffer-contract.v1"
    assert contract["entry_profile"] == "borrowed-buffers-u32-v1"
    assert contract["workspace_bytes"] == 0 and contract["reply_header_bytes"] == 64
    assert contract["maximum_width"] == 256
    assert contract["maximum_prior_interval"] == (1 << 64) - 1
    assert contract["original_command_limits"] == LIMITS
    kernel = track(report, hia / "neuron_temporal_trace.hepta")
    assert all(kernel[key] == contract["source_" + key] for key in ("bytes", "sha256", "git_blob"))
    rows = contract["qualification_sources"]
    assert isinstance(rows, list) and len(rows) == len(CURRENT_PATHS)
    assert {row["path"] for row in rows} == set(CURRENT_PATHS)
    assert len({row["path"] for row in rows}) == len(rows)
    for row in rows:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        actual = track(report, ROOT / row["path"])
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), row["path"]
    report["source_contract"] = track(report, path)
    track(report, FIXTURE / "manifest.json")


def run(args, report):
    directory = args.library_dir.resolve(strict=True)
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    admit_sources(directory, args.build_profile, report)
    rows = cases()
    assert len(rows) == 3206 and sum(len(row["ticks"]) for row in rows) == 5622
    report["case_inventory"] = [
        {"id": index, "family": row["family"], "label": row["label"], "steps": len(row["ticks"])}
        for index, row in enumerate(rows)
    ]
    input_path = work / "whole-object-input.bin"
    write_scenarios(input_path, rows)
    report["original_input"] = track(report, input_path)
    assert report["original_input"]["bytes"] == 9_593_696
    assert report["original_input"]["sha256"] == "7d2782b8b9af632a8e1fbd219847eacb9fc8f3cca72570e989d42a26e7490167"
    binaries = compile_versions(work, args.rustc, args.cargo, directory, report)
    assert len(binaries) == 6
    answers = {}
    for label, binary in binaries.items():
        output = work / f"{label}.objects"
        command([binary, input_path, output], work, "execute-" + label, report)
        answers[label] = output
        report.setdefault("complete_owner_outputs", {})[label] = track(report, output)
    original = answers["original-checked"]
    report["complete_byte_comparisons"] = {
        label: {"equal_bytes": equal_files(original, output), "passed": True}
        for label, output in answers.items() if label != "original-checked"
    }
    original_results(rows, original, report)
    report["original_rust_oracle_executed"] = True
    report["actual_current_default_and_native_owner_executed"] = True
    report["native_symbols"] = []
    for filename, symbol in (
        ("neuron_temporal_trace.so", "f0"),
        ("libcodex_hia_neuron_temporal_trace.so", "codex_hia_neuron_temporal_trace"),
    ):
        library = directory / filename
        pin = track(report, library)
        result = work / f"raw-{symbol}.json"
        try:
            command([sys.executable, "-B", HERE / "neuron_temporal_trace_raw.py",
                     "--library", library, "--symbol", symbol,
                     "--library-sha256", pin["sha256"],
                     "--original-output", original, "--report", result],
                    work, "execute-raw-" + symbol, report)
        finally:
            if result.exists():
                row = json.loads(result.read_bytes())
                row["report"] = track(report, result)
                report["native_symbols"].append(row)
        assert result.exists() and report["native_symbols"][-1]["passed"]
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--cargo", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {
        "schema": "codex.hia.neuron-temporal-trace-abi.v1", "passed": False,
        "inputs": {}, "skipped": 0, "retries": 0, "original_cases": 0,
        "original_rust_oracle_executed": False,
        "actual_current_default_and_native_owner_executed": False,
        "whole_neuron_owner_qualified": False, "default_binary_composition_proved": False,
        "original_command_limits": dict(LIMITS),
        "semantic_reference": "Complete byte-exact f7d5b681 TemporalTrace objects, real unchanged Types/CognitiveTypes/InferCore/Neuron crates and original dependency patch closure; two Rust profiles, current default and current HIA native, full before/after/request/return/checkpoint bytes. No Python quotient/digest oracle.",
    }
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row.get("verified", {}).values())
                                     for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row.get("attempted", {}).values())
                                                for row in report.get("native_symbols", []))
        try:
            unchanged(report)
            assert recheck_inputs(report), "qualification input changed"
            report["inputs_unchanged"] = True
        except BaseException as error:
            report["passed"] = False
            report["input_recheck_error"] = f"{type(error).__name__}: {error}"
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                      ("passed", "original_cases", "original_transitions", "native_calls")}))


if __name__ == "__main__":
    main()
