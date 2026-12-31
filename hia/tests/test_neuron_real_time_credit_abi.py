#!/usr/bin/env python3
"""Exact full-domain real-time arithmetic against both actual ABI symbols."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time

from neuron_real_time_credit_cases import Q, U64, cases, frame
from neuron_real_time_credit_oracle import compile_original
from test_neuron_plasticity_abi import Probe, words
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def malformed():
    for operation in range(3, 7):
        sample = frame(operation, 7, Q // 2, Q // 2 if operation == 5 else 0)
        raw = words(*sample)
        for length in list(range(128)) + [129, 136]:
            yield f"length/{operation}/{length}", raw[:length] + bytes(max(0, length - len(raw)))
        changes = {0: [0, 2, U64], 1: [0, 1, 2, 7, U64]}
        changes.update({index: [1, U64] for index in range(5, 16)})
        if operation in [3, 6]:
            changes.update({3: [0], 4: [1, U64]})
        elif operation == 4:
            changes.update({3: [Q + 1, U64], 4: [1, U64]})
        else:
            changes[4] = [Q + 1, U64]
        for index, values in changes.items():
            for value in values:
                changed = sample.copy()
                changed[index] = value
                yield f"word/{operation}/{index}/{value}", words(*changed)


def run(args, report):
    work = args.report.with_suffix(".real-time-originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    report.update(schema="codex.hia.neuron-real-time-credit-abi.v1", passed=False,
                  semantic_reference="Exact frozen 55298 real-time Rust and original temporal math",
                  product_runtime_qualification=False, skipped=0, retries=0)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    paths = [Path(__file__), HERE / "neuron_real_time_credit_cases.py",
             HERE / "neuron_real_time_credit_oracle.py", HERE / "neuron_temporal_credit_oracle.py",
             HERE / "test_neuron_plasticity_abi.py",
             HERE.parent / "neuron_temporal_credit.contract.json"]
    paths += list((HERE / "fixtures/neuron_real_time_credit").iterdir())
    paths += list((HERE / "fixtures/neuron_temporal_credit").iterdir())
    for path in paths:
        report["inputs"][str(path.resolve())] = sha(path)
    corpus = list(cases())
    oracle = compile_original(work, args.rustc, report)
    inp, out = work / "input.txt", work / "output.txt"
    inp.write_text("".join(" ".join(map(str, row)) + "\n" for _, row in corpus))
    with inp.open("rb") as source, out.open("xb") as destination, (work / "oracle.stderr").open("xb") as stderr:
        completed = subprocess.run([str(oracle)], stdin=source, stdout=destination,
                                   stderr=stderr, timeout=120)
    assert completed.returncode == 0, "frozen original execution failed"
    answers = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(answers) == len(corpus)
    frames = [(label, words(*row), words(*answer)) for (label, row), answer in zip(corpus, answers)]
    report.update(original_cases=len(corpus), oracle_input_sha256=sha(inp),
                  oracle_output_sha256=sha(out), request_bytes=128, reply_bytes=64,
                  full_domain="all i64 rewards/states and all u64 elapsed/tau parameters; finite edge/random corpus plus representation proof, not exhaustive enumeration",
                  native_symbols=[])
    for filename, symbol in [("neuron_temporal_credit.so", "f0"),
                             ("libcodex_hia_neuron_temporal_credit.so", "codex_hia_neuron_temporal_credit")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for label, raw, reply in frames:
                probe.call(raw, reply, label)
            selected = [next(row for row in frames if row[0].startswith(prefix))
                        for prefix in ["decay/", "weighted/", "blend/", "due/"]]
            for index, (_, raw, reply) in enumerate(selected):
                for capacity in range(64):
                    probe.call(raw, None, f"short/{index}/{capacity}", capacity, SHORT)
                for capacity in [64, 65, 97, 1048576]:
                    probe.call(raw, reply, f"capacity/{index}/{capacity}", capacity)
                for size in [1, 8, 33, 1048576, 1048577, U64]:
                    probe.call(raw, None, f"workspace/{index}/{size}", 64, INVALID,
                               bytes([0x57]) * min(size, 33), (128, 64, size))
                for field in range(3):
                    for size in [1048577, U64]:
                        lengths = [128, 64, 0]
                        lengths[field] = size
                        probe.call(raw, None, f"oversized/{index}/{field}/{size}",
                                   64, INVALID, declared=lengths)
            for label, raw in malformed():
                for capacity in [0, 63, 64, 97]:
                    probe.call(raw, None, f"malformed/{label}/{capacity}", capacity, INVALID)
            def concurrent(index):
                label, raw, reply = frames[index * 79 % len(frames)]
                probe.call(raw, reply, f"concurrent/{index}/{label}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({
            "filename": filename, "symbol": symbol, "sha256": sha(directory / filename),
            "counts": dict(probe.counts), "transcript": str(transcript),
            "transcript_sha256": sha(transcript),
        })
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    started = time.monotonic()
    report = {"passed": False}
    try:
        run(args, report)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps({key: report[key] for key in ["passed", "original_cases", "native_calls"]}))


if __name__ == "__main__":
    main()
