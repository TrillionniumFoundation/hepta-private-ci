#!/usr/bin/env python3
"""Compare both native entries against complete fixed Rust, including ABI guards."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import sys
import time

from automation_interval_math_oracle import command, identity
from neuron_f32_q24_cases import cases, malformed, request
from neuron_f32_q24_oracle import FIXTURE, compile_originals
from test_automation_interval_math_abi import Guard, Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GROUPS = {"original": 78, "exponent-fraction": 165304, "ties-and-neighbors": 46194,
          "range-neighbors": 1992, "deterministic-full-bits": 65532}


def track(report, path):
    path = path.resolve(strict=True)
    row = identity(path)
    old = report["inputs"].get(str(path))
    assert old is None or old == row["sha256"], "input changed during qualification"
    report["inputs"][str(path)] = row["sha256"]
    return row


def bulk_call(probe, bits, body, output):
    raw = request(bits)
    source = Guard(raw)
    reply = Guard(bytes([0x6D]) * 48)
    workspace = Guard(b"")
    code = probe.function(source.pointer, len(raw), reply.pointer, 48, workspace.pointer, 0)
    actual = bytes(reply.raw)[33:65]
    output.write(struct.pack("<Q", code) + actual)
    assert code == 32, (hex(bits), code)
    source.verify(raw)
    workspace.verify(b"")
    reply.verify(body + bytes([0x6D]) * 16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    root = HERE.parent.parent
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    lock = json.loads((hia / "toolchain.json").read_bytes())
    assert list(build["modules"]) == lock["modules"]
    assert "neuron_f32_q24" in build["modules"]
    contract_path = hia / "neuron_f32_q24.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-f32-q24-buffer-contract.v1"
    assert contract["abi"] == "borrowed-buffers-u32-v1"
    assert contract["symbol"] == "codex_hia_neuron_f32_q24"
    assert contract["request"]["bytes"] == 16 and contract["reply"]["bytes"] == 32
    kernel = track(report, hia / "neuron_f32_q24.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    paths = [Path(__file__), HERE / "neuron_f32_q24_cases.py", HERE / "neuron_f32_q24_oracle.py",
             HERE / "neuron_f32_q24_original.rs", HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py", contract_path,
             root / "codex-rs/hepta-neuron/src/f32_q24_input_native.rs",
             root / "codex-rs/hepta-neuron/src/lib.rs", root / "codex-rs/hepta-neuron/Cargo.toml",
             root / "codex-rs/utils/hia-native/Cargo.toml", root / "codex-rs/utils/hia-native/build.rs",
             root / "codex-rs/utils/hia-native/src/lib.rs",
             root / "codex-rs/utils/hia-native/src/neuron_f32_q24.rs",
             hia / "joint_module_roles.json"]
    paths += sorted((root / FIXTURE).iterdir())
    for path in paths:
        track(report, path)
    rows = cases()
    assert len(rows) == len({bits for bits, _ in rows}) == 279100
    assert Counter(group for _, group in rows) == GROUPS
    assert len(list(malformed())) == 25
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<I", bits) for bits, _ in rows))
    answer_paths = {name: command([binary], work, f"execute-{name}", report, stdin_path=input_path)
                    for name, binary in binaries.items()}
    answers = answer_paths["checked"].read_bytes()
    assert answers == answer_paths["optimized"].read_bytes(), "Rust build profiles disagree"
    assert len(answers) == len(rows) * 32, "partial original reference output"
    statuses = Counter()
    for index, (bits, _) in enumerate(rows):
        version, status, value, echo = struct.unpack_from("<4Q", answers, index * 32)
        assert version == 1 and echo == bits and status in (0, 1, 2)
        assert status == 0 or value == 0
        statuses[status] += 1
    assert set(statuses) == {0, 1, 2}
    report.update(original_cases=len(rows), original_groups=GROUPS,
                  original_status_counts=dict(statuses), original_profiles_equal=True,
                  original_input=track(report, input_path),
                  original_outputs={name: track(report, path) for name, path in answer_paths.items()})
    index_by_word = {bits: index for index, (bits, _) in enumerate(rows)}

    def expected(bits):
        index = index_by_word[bits]
        return answers[index * 32:(index + 1) * 32]

    report["native_symbols"] = []
    for filename, symbol in [("neuron_f32_q24.so", "f0"),
                             ("libcodex_hia_neuron_f32_q24.so", "codex_hia_neuron_f32_q24")]:
        trace = work / f"{symbol}.boundaries.jsonl"
        bulk = work / f"{symbol}.observations.bin"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        attempted, verified = Counter(), Counter()
        with trace.open("x", encoding="utf-8") as transcript, bulk.open("xb") as observations:
            probe = Probe(directory / filename, symbol, transcript)
            try:
                for index, (bits, group) in enumerate(rows):
                    attempted[group] += 1
                    bulk_call(probe, bits, answers[index * 32:(index + 1) * 32], observations)
                    verified[group] += 1
                for bits in (0, 0x41000001, 0x7FC00000):
                    for capacity in range(32):
                        probe.call(request(bits), SHORT, None, f"capacity/{bits}-{capacity}", capacity=capacity)
                    for capacity in (32, 33, 64, 257):
                        probe.call(request(bits), 32, expected(bits), f"capacity/{bits}-{capacity}", capacity=capacity)
                    for length in (1, 8, 33):
                        for capacity in (0, 31, 32, 80):
                            probe.call(request(bits), INVALID, None, f"workspace/{bits}-{length}-{capacity}",
                                       capacity=capacity, workspace=bytes([0x57]) * length)
                for label, raw in malformed():
                    for capacity in (0, 31, 32, 80):
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)

                def concurrent(index):
                    bits, _ = rows[index * 997 % len(rows)]
                    probe.call(request(bits), 32, expected(bits), f"concurrent/{index}", capacity=48)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                transcript.flush()
                observations.flush()
                entry.update(attempted=dict(attempted + probe.counts),
                             verified=dict(verified + probe.verified),
                             boundary_transcript=identity(trace),
                             binary_observations=identity(bulk),
                             binary_observation_format="one LE u64 return followed by exact 32 output bytes per ordered workload word")
        assert attempted == verified == GROUPS
        assert probe.counts == probe.verified == {"capacity": 108, "workspace": 36,
                                                  "malformed": 100, "concurrent": 256}
        assert entry["attempted"] == entry["verified"]
    report["passed"] = True


def main():
    if sys.flags.optimize:
        raise RuntimeError("qualification requires unoptimized Python")
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists(), "fresh output required"
    report = {"schema": "codex.hia.neuron-f32-q24-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "full_binary32_domain_exhausted": False, "whole_owner_migrated": False,
              "f32le_shared_encoder_qualified": False, "default_product_dispatch_qualified": False,
              "semantic_reference": "Complete fixed-70fcd Rust source; no substituted Python or floating-point oracle"}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report["passed"] = False
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        report["native_calls"] = sum(sum(p["verified"].values()) for p in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(p["attempted"].values()) for p in report.get("native_symbols", []))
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
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
