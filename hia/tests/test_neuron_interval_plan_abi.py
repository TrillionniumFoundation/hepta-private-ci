#!/usr/bin/env python3
"""Verify both native interval entries against two compiled exact-original oracles."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from neuron_interval_plan_cases import cases, malformed, request
from neuron_interval_plan_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "neuron_interval_plan" in build["modules"]
    contract_path = hia / "neuron_interval_plan.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-interval-plan-buffer-contract.v1"
    kernel = track(report, hia / "neuron_interval_plan.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 96 and contract["reply"]["bytes"] == 128
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "neuron_interval_plan_cases.py",
             HERE / "neuron_interval_plan_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["blocks"].values()]
    for path in paths:
        track(report, path)
    rows, precedence, valid = cases()
    assert len(rows) == len(set(rows)) and {row[0] for row in rows} == {0, 1, 2}
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(request(row) for row in rows))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(rows) * 128, "partial original output"
    assert answers["checked"] == answers["optimized"], "baseline depends on overflow profile"
    expected = [answers["checked"][start:start + 128]
                for start in range(0, len(answers["checked"]), 128)]
    statuses = Counter()
    for row, body in zip(rows, expected):
        words = struct.unpack("<16Q", body)
        assert words[0] == 1 and words[5:13] == row and words[13:] == (0, 0, 0)
        assert words[1] in range(6)
        assert words[1] == 0 or words[2:5] == (0, 0, 0)
        statuses[words[1]] += 1
    assert set(statuses) == set(range(6)), statuses
    report["precedence_cases"] = []
    for label, row, status in precedence:
        body = expected[rows.index(row)]
        assert struct.unpack("<16Q", body)[1] == status, label
        if label == "age-preserves-event-budget":
            assert struct.unpack("<16Q", body)[2:5] == (4, 3, 4096)
        report["precedence_cases"].append({"label": label, "row": row, "status": status})
    report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                  original_profiles_equal=True, native_symbols=[])
    valid_index = rows.index(valid)
    for filename, symbol in [("neuron_interval_plan.so", "f0"),
                             ("libcodex_hia_neuron_interval_plan.so", "codex_hia_neuron_interval_plan")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (row, body) in enumerate(zip(rows, expected)):
                    probe.call(request(row), 128, body, f"oracle/{index}", capacity=128)
                for capacity in range(128):
                    probe.call(request(valid), SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [129, 136, 257]:
                    probe.call(request(valid), 128, expected[valid_index], f"capacity/{capacity}",
                               capacity=capacity)
                for label, frame in malformed(valid):
                    for capacity in [0, 127, 128, 257]:
                        probe.call(frame, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, 127, 128, 257]:
                        probe.call(request(valid), INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)

                def concurrent(index):
                    chosen = (index * 71) % len(rows)
                    probe.call(request(rows[chosen]), 128, expected[chosen],
                               f"concurrent/{index}", capacity=128)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"], entry
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.neuron-interval-plan-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact numeric block from baseline 9f8d40, compiled with overflow checks enabled and disabled. Rust type/stream adapters contain no interval arithmetic. Full public API comparisons live in continuous_time_original_tests.rs."}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(p["verified"].values()) for p in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(p["attempted"].values())
                                                for p in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "raw qualification input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"],
                      "native_calls": report["native_calls"]}, sort_keys=True))


if __name__ == "__main__":
    main()
