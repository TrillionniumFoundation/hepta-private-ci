#!/usr/bin/env python3
"""Compare both real native output-plan entries with the fixed original Rust body."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from neuron_output_plan_cases import cases, malformed, request
from neuron_output_plan_oracle import MANIFEST, compile_originals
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


def split_frames(raw):
    frames = []
    offset = 0
    while offset < len(raw):
        assert offset + 8 <= len(raw), "partial original length"
        size = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        assert offset + size <= len(raw), "partial original output"
        frames.append(raw[offset:offset + size])
        offset += size
    assert offset == len(raw)
    return frames


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "neuron_output_plan" in build["modules"]
    contract_path = hia / "neuron_output_plan.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-output-plan-buffer-contract.v1"
    kernel = track(report, hia / "neuron_output_plan.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["maximum_bytes"] == 2176
    assert contract["reply"]["maximum_bytes"] == 4288 and contract["workspace_bytes"] == 0
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "neuron_output_plan_cases.py",
             HERE / "neuron_output_plan_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["blocks"].values()]
    for path in paths:
        track(report, path)
    rows, boundaries, valid = cases()
    assert len(rows) == len(set(rows)) and rows
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    frames = [request(row) for row in rows]
    input_path.write_bytes(b"".join(struct.pack("<Q", len(frame)) + frame for frame in frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert answers["checked"] == answers["optimized"], "baseline depends on overflow profile"
    expected = split_frames(answers["checked"])
    assert len(expected) == len(rows), "missing original result"
    statuses = Counter()
    for frame, body in zip(frames, expected):
        words = struct.unpack("<8Q", body[:64])
        assert words[0] == 1 and words[1] in (0, 1, 2) and words[6:] == (len(frame), 0)
        assert body[64:64 + len(frame)] == frame
        assert len(body) == 64 + len(frame) + words[5] * 8
        assert words[1] == 0 or words[2:6] == (0, 0, 0, 0)
        statuses[words[1]] += 1
    assert set(statuses) == {0, 1, 2}
    report["boundary_cases"] = []
    for label, row, status, abstain in boundaries:
        words = struct.unpack("<8Q", expected[rows.index(row)][:64])
        assert (words[1], words[4]) == (status, abstain), label
        report["boundary_cases"].append({"label": label, "status": status, "abstain": abstain,
                                         "original_case_index": rows.index(row)})
    report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                  original_profiles_equal=True, native_symbols=[])
    valid_index = rows.index(valid)
    for filename, symbol in [("neuron_output_plan.so", "f0"),
                             ("libcodex_hia_neuron_output_plan.so", "codex_hia_neuron_output_plan")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (frame, body) in enumerate(zip(frames, expected)):
                    probe.call(frame, len(body), body, f"oracle/{index}", capacity=len(body))
                body = expected[valid_index]
                for capacity in range(len(body)):
                    probe.call(request(valid), SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [len(body) + 1, 4288, 8192, 1 << 20]:
                    probe.call(request(valid), len(body), body, f"capacity/{capacity}", capacity=capacity)
                for label, frame in malformed(valid):
                    for capacity in [0, len(body) - 1, 4288]:
                        probe.call(frame, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, len(body) - 1, 4288]:
                        probe.call(request(valid), INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)
                for status in [1, 2]:
                    index = next(i for i, value in enumerate(expected)
                                 if struct.unpack_from("<Q", value, 8)[0] == status)
                    body = expected[index]
                    for capacity in [0, len(body) - 1]:
                        probe.call(frames[index], SHORT, None, f"error-capacity/{status}-{capacity}",
                                   capacity=capacity)
                    probe.call(frames[index], len(body), body, f"semantic-error/{status}", capacity=4288)
                largest = next(i for i, value in enumerate(expected) if len(value) == 4288)
                probe.call(frames[largest], SHORT, None, "maximum/short", capacity=4287)
                probe.call(frames[largest], 4288, expected[largest], "maximum/exact", capacity=4288)
                probe.call(frames[largest] + b"\0", INVALID, None, "maximum/trailing", capacity=4288)

                def concurrent(index):
                    chosen = (index * 71) % len(rows)
                    body = expected[chosen]
                    probe.call(frames[chosen], len(body), body, f"concurrent/{index}", capacity=4288)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"]
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.neuron-output-plan-abi.v1", "passed": False, "inputs": {},
              "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact fixed-00f935 Rust statements with original u128 ceiling and u32 conversion, compiled with overflow checks enabled and disabled. This is the actual runtime post-calibration plan; no Python arithmetic oracle or persistent-owner migration."}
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
