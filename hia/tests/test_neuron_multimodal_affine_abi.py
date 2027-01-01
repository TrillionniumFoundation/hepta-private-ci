#!/usr/bin/env python3
"""Qualify Q24 affine rows and the complete original/default/native public owner."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import sys
import time
import traceback

from automation_interval_math_oracle import command
from neuron_multimodal_affine_cases import H, malformed, owner_extras, owner_request, raw_request, rows
from neuron_multimodal_affine_oracle import compile_versions
from neuron_temporal_trace_execution import identity, track
from neuron_temporal_trace_oracle import equal_files
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def complete_frames(path, expected_count):
    raw = path.read_bytes()
    values, at = [], 0
    while at < len(raw):
        assert at + 8 <= len(raw), "partial original length"
        length, = struct.unpack_from("<Q", raw, at)
        at += 8
        assert length <= len(raw) - at, "partial original object"
        values.append(raw[at:at + length])
        at += length
    assert len(values) == expected_count, "original owner population differs"
    return values


def raw_answer(owner, count):
    assert len(owner) >= 16
    version, status = struct.unpack_from("<2Q", owner)
    assert version == 1 and status in (0, 1)
    if status:
        length, = struct.unpack_from("<Q", owner, 16)
        assert len(owner) == 24 + length
        error = owner[24:].decode()
        assert error == 'OutputRangeViolation { modality: "modality:affine" }', error
        return struct.pack("<4Q", 1, count, 1, 0)
    _, _, generation, missing, width, vector = struct.unpack_from("<6Q", owner)
    assert (generation, missing, width, vector) == (1, 0, 1, 2)
    assert len(owner) == 144 + vector * 8
    value, mask = struct.unpack_from("<2q", owner, 144)
    assert mask == 0 and -H <= value <= H
    return struct.pack("<3Qq", 1, count, 0, value)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
    build = json.loads((directory / "build.json").read_bytes())
    assert list(build["modules"]) == lock["modules"]
    assert "neuron_multimodal_affine" in build["modules"]
    contract_path = ROOT / "hia/neuron_multimodal_affine.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-multimodal-affine-buffer-contract.v1"
    assert contract["abi"] == "borrowed-buffers-u32-v1"
    assert contract["symbol"] == "codex_hia_neuron_multimodal_affine"
    kernel = track(report, ROOT / "hia/neuron_multimodal_affine.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    for path in (
        Path(__file__).resolve(), contract_path,
        HERE / "neuron_multimodal_affine_cases.py", HERE / "neuron_multimodal_affine_oracle.py",
        HERE / "neuron_multimodal_affine_driver.rs.txt", HERE / "neuron_multimodal_affine_root.rs.txt",
        HERE / "neuron_multimodal_affine_main.rs.txt", HERE / "neuron_temporal_trace_oracle.py",
        HERE / "neuron_temporal_trace_dependencies.py", HERE / "neuron_temporal_trace_execution.py",
        HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
        HERE / "test_network_host_abi.py", ROOT / "hia/toolchain.json",
        ROOT / "hia/joint_module_roles.json", ROOT / "hia/validate.py",
    ):
        track(report, path)
    population = list(rows())
    requests = [owner_request(len(f), 1, f, w, [b]) for _, f, w, b in population]
    extras = list(owner_extras())
    requests += [body for _, body, _ in extras]
    expected_calls = [1] * len(population) + [count for _, _, count in extras]
    input_path = work / "complete-owner-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(body)) + body for body in requests))
    report["owner_input"] = track(report, input_path)
    report["numeric_rows"] = len(population)
    report["owner_cases"] = len(requests)
    report["numeric_groups"] = dict(Counter(label for label, _, _, _ in population))
    binaries = compile_versions(work, args.rustc, args.cargo, directory, report)
    assert set(binaries) == {
        f"{version}-{profile}" for version in ("original", "current-default", "current-native")
        for profile in ("checked", "optimized")
    }
    outputs, call_reports = {}, {}
    report["owner_outputs"], report["owner_native_calls"] = {}, {}
    for name, binary in binaries.items():
        counts = work / f"{name}.calls.bin"
        output = command([binary, counts], work, f"execute-{name}", report, stdin_path=input_path)
        outputs[name] = output
        report["owner_outputs"][name] = track(report, output)
        actual_counts = counts.read_bytes()
        assert len(actual_counts) == len(requests) * 8
        actual = list(struct.unpack(f"<{len(requests)}Q", actual_counts))
        expected = expected_calls if name.startswith("current-native-") else [0] * len(requests)
        assert actual == expected, (name, "actual production native dispatch differs")
        call_reports[name] = actual
        report["owner_native_calls"][name] = {
            "observations": track(report, counts), "calls": sum(actual),
            "cases": len(actual), "exact_per_case_counts_verified": True,
        }
    authority = outputs["original-checked"]
    for name, path in outputs.items():
        equal_files(authority, path)
    report["six_complete_owner_profiles_identical"] = True
    observed = complete_frames(authority, len(requests))
    answers = [raw_answer(value, len(row[1])) for value, row in zip(observed, population)]
    report["raw_semantic_statuses"] = dict(Counter(struct.unpack_from("<Q", x, 16)[0] for x in answers))
    assert set(report["raw_semantic_statuses"]) == {0, 1}
    report["native_symbols"] = []
    for filename, symbol in (("neuron_multimodal_affine.so", "f0"),
                              ("libcodex_hia_neuron_multimodal_affine.so", "codex_hia_neuron_multimodal_affine")):
        trace = work / f"{symbol}.boundaries.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with trace.open("x", encoding="utf-8") as transcript:
            probe = Probe(directory / filename, symbol, transcript)
            try:
                for (label, features, weights, bias), answer in zip(population, answers):
                    probe.call(raw_request(features, weights, bias), 32, answer,
                               "numeric/" + label, capacity=49)
                for index in (0, len(population) - 1):
                    _, features, weights, bias = population[index]
                    for capacity in (0, 1, 7, 8, 23, 24, 31, 32, 33, 49):
                        enough = capacity >= 32
                        probe.call(raw_request(features, weights, bias), 32 if enough else SHORT,
                                   answers[index] if enough else None, f"capacity/{index}-{capacity}",
                                   capacity=capacity)
                for label, raw in malformed():
                    for capacity in (0, 31, 32, 49):
                        probe.call(raw, INVALID, None, "malformed/" + label, capacity=capacity)
                valid = raw_request([1], [1], 0)
                for length in (1, 8, 33):
                    for capacity in (0, 31, 32, 49):
                        probe.call(valid, INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)
                for location in (16, 24, 32):
                    for bad in (H + 1, -H - 1, (1 << 63) - 1, -(1 << 63)):
                        raw = bytearray(valid)
                        struct.pack_into("<q", raw, location, bad)
                        for capacity in (0, 31, 32, 49):
                            probe.call(bytes(raw), INVALID if capacity >= 32 else SHORT, None,
                                       f"input-range/{location}-{bad}-{capacity}", capacity=capacity)

                def concurrent(index):
                    selected = index * 37 % len(population)
                    _, features, weights, bias = population[selected]
                    probe.call(raw_request(features, weights, bias), 32, answers[selected],
                               f"concurrent/{index}", capacity=49)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                transcript.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(trace))
        assert probe.counts == probe.verified
        assert probe.counts["numeric"] == len(population)
        assert probe.counts["capacity"] == 20 and probe.counts["workspace"] == 12
        assert probe.counts["malformed"] == len(list(malformed())) * 4
        assert probe.counts["input-range"] == 48 and probe.counts["concurrent"] == 256
    report["passed"] = True


def main():
    if sys.flags.optimize:
        raise RuntimeError("qualification requires unoptimized Python")
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists(), "fresh output required"
    report = {"schema": "codex.hia.neuron-multimodal-affine-abi.v1", "passed": False,
              "inputs": {}, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_owner_migrated": False, "default_product_dispatch_qualified": False}
    started, failure = time.monotonic(), None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report["error"] = f"{type(error).__name__}: {error}"
        report["traceback"] = traceback.format_exc()
        report["passed"] = False
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values()) for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "qualification inputs changed"
        except BaseException as error:
            report["passed"] = False
            report["input_recheck_error"] = f"{type(error).__name__}: {error}"
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "numeric_rows", "owner_cases", "native_calls")}))


if __name__ == "__main__":
    main()
