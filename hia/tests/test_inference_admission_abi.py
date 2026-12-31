#!/usr/bin/env python3
"""Verify both legacy-library entries against the exact original Rust validator."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from inference_admission_cases import cases, malformed
from inference_admission_oracle import MANIFEST, compile_originals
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
    assert "inference_admission" in build["modules"]
    contract_path = hia / "inference_admission.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.inference-admission-buffer-contract.v1"
    kernel = track(report, hia / "inference_admission.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 136 and contract["reply"]["bytes"] == 160
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "inference_admission_cases.py", HERE / "inference_admission_oracle.py",
             MANIFEST, contract_path, HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["blocks"].values()]
    for path in paths:
        track(report, path)
    frames, valid = cases()
    assert len(frames) == len(set(frames))
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(frames) * 160
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    expected = [answers["checked"][at:at + 160] for at in range(0, len(answers["checked"]), 160)]
    statuses = Counter()
    for frame, body in zip(frames, expected):
        words = struct.unpack("<20Q", body)
        header = struct.unpack("<17Q", frame)
        assert words[0] == 1 and words[1] in range(16)
        assert words[2:18] == header[1:] and words[18:] == (0, 0)
        statuses[words[1]] += 1
    valid_body = expected[frames.index(valid)]
    assert struct.unpack("<20Q", valid_body)[1] == 0
    assert set(statuses) == set(range(16))
    report.update(original_cases=len(frames), original_status_counts=dict(statuses),
                  original_profiles_equal=True, native_symbols=[])
    for filename, symbol in [("inference_admission.so", "f0"),
                             ("libcodex_hia_inference_admission.so", "codex_hia_inference_admission")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (frame, body) in enumerate(zip(frames, expected)):
                    probe.call(frame, 160, body, f"oracle/{index}", capacity=160)
                for capacity in range(160):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [161, 168, 257]:
                    probe.call(valid, 160, valid_body, f"capacity/{capacity}", capacity=capacity)
                for label, frame in malformed(valid):
                    for capacity in [0, 159, 160, 257]:
                        probe.call(frame, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, 159, 160, 257]:
                        probe.call(valid, INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)

                def concurrent(index):
                    chosen = (index * 71) % len(frames)
                    probe.call(frames[chosen], 160, expected[chosen],
                               f"concurrent/{index}", capacity=160)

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
    report = {"schema": "codex.hia.inference-admission-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact original legacy validator with opaque identity/equality scaffolding. Typed tests use real StableId and hashes and the unchanged execute/receipt path. No current daemon caller is claimed."}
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
