#!/usr/bin/env python3
"""Frozen Rust temporal arithmetic against both actual native ABI entry symbols."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

from neuron_temporal_credit_cases import L1, Q, U64, cases, finish, step
from neuron_temporal_credit_oracle import compile_original
from test_neuron_plasticity_abi import Probe, words
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def malformed():
    sample = step([L1, 0], [Q, -Q], [([Q, 0], [Q, 0]), ([0, Q], [0, Q])],
                  processed=1, sums=[1, -1])
    final = finish([L1, -L1], 1)
    for op, values in [(1, sample), (2, final)]:
        raw = words(*values)
        for length in list(range(len(raw))) + [len(raw) + 1, len(raw) + 8]:
            yield f"length/{op}/{length}", raw[:length] + bytes(max(0, length - len(raw)))
        changes = {0: [0, 2, U64], 1: [0, 3, U64], 2: [0, 257, U64],
                   9: [0, L1 + 1, U64], 10: [0, L1 + 1, U64]}
        changes.update({i: [1, U64] for i in range(12, 16)})
        if op == 1:
            changes.update({3: [0, 257, U64], 4: [0, 9, U64], 5: [1024, U64],
                            7: [Q + 1, U64], 8: [Q + 1, U64], 11: [4, U64],
                            16: [L1 + 1, 1 << 63], 18: [Q + 1, 1 << 63],
                            20: [Q + 1, 1 << 63], 22: [Q + 1, 1 << 63],
                            24: [Q + 1, 1 << 63], 26: [Q + 1, 1 << 63],
                            28: [L1 + 1, 1 << 63]})
        else:
            changes.update({5: [0, 1025, U64], 16: [L1 + 1, 1 << 63]})
            changes.update({i: [1, U64] for i in [3, 4, 6, 7, 8, 11]})
        for index, alternatives in changes.items():
            for value in alternatives:
                changed = values.copy()
                changed[index] = value
                yield f"word/{op}/{index}/{value}", words(*changed)
    for index in [17, 21, 23, 24, 26]:
        changed = sample.copy()
        # Add individually valid components to an already full L1 vector.
        changed[index] = 1
        yield f"norm/{index}", words(*changed)
    yield "one-group-shuffle", words(*step([Q], [Q], [([Q], [Q])], arm=1))
    yield "zero-count-nonzero-state", words(*finish([1], 0))
    yield "step-zero-count-nonzero-state", words(*step([Q], [Q], [([Q], [Q])], sums=[1]))


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    paths = [Path(__file__), HERE / "neuron_temporal_credit_cases.py",
             HERE / "neuron_temporal_credit_oracle.py", HERE / "test_neuron_plasticity_abi.py",
             HERE.parent / "neuron_temporal_credit.contract.json"]
    paths += list((HERE / "fixtures/neuron_temporal_credit").iterdir())
    for path in paths:
        report["inputs"][str(path.resolve())] = sha(path)
    corpus = list(cases())
    oracle = compile_original(work, args.rustc, report)
    inp, out = work / "original-input.txt", work / "original-output.txt"
    inp.write_text("".join(" ".join(map(str, row)) + "\n" for _, row in corpus))
    with inp.open("rb") as source, out.open("xb") as destination, (work / "oracle.stderr").open("xb") as stderr:
        completed = subprocess.run([str(oracle)], stdin=source, stdout=destination,
                                   stderr=stderr, timeout=120)
    assert completed.returncode == 0, "frozen original execution failed"
    answers = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(answers) == len(corpus)
    report.update(original_cases=len(corpus), oracle_input_sha256=sha(inp), oracle_output_sha256=sha(out),
                  maximum_request_bytes=max(len(row) * 8 for _, row in corpus),
                  maximum_reply_bytes=max(len(row) * 8 for row in answers))
    assert report["maximum_request_bytes"] == 544960
    assert report["maximum_reply_bytes"] == 2112
    frames = [(label, words(*row), words(*answer)) for (label, row), answer in zip(corpus, answers)]
    report["native_symbols"] = []
    for filename, symbol in [("neuron_temporal_credit.so", "f0"),
                             ("libcodex_hia_neuron_temporal_credit.so", "codex_hia_neuron_temporal_credit")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for label, raw, reply in frames:
                probe.call(raw, reply, label)
            selected = [frames[0], next(row for row in frames if row[0].startswith("maximum/")),
                        next(row for row in frames if row[0].startswith("projection/2/")),
                        next(row for row in frames if row[0].startswith("projection/256/"))]
            for index, (_, raw, reply) in enumerate(selected):
                for capacity in range(len(reply)):
                    probe.call(raw, None, f"short/{index}/{capacity}", capacity, SHORT)
                for capacity in [len(reply), len(reply) + 1, len(reply) + 33, 1048576]:
                    probe.call(raw, reply, f"capacity/{index}/{capacity}", capacity)
                for size in [1, 8, 33, 1048576, 1048577, U64]:
                    probe.call(raw, None, f"workspace/{index}/{size}", len(reply), INVALID,
                               bytes([0x57]) * min(size, 33), (len(raw), len(reply), size))
                for field in range(3):
                    for size in [1048577, U64]:
                        lengths = [len(raw), len(reply), 0]
                        lengths[field] = size
                        probe.call(raw, None, f"oversized/{index}/{field}/{size}",
                                   len(reply), INVALID, declared=lengths)
            for label, raw in malformed():
                for capacity in [0, 31, 64, 2113]:
                    probe.call(raw, None, f"malformed/{label}/{capacity}", capacity, INVALID)
            def concurrent(index):
                label, raw, reply = frames[index * 71 % len(frames)]
                probe.call(raw, reply, f"concurrent/{index}/{label}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({
            "filename": filename, "symbol": symbol, "sha256": sha(directory / filename),
            "counts": dict(probe.counts), "transcript": str(transcript), "transcript_sha256": sha(transcript),
        })
    # This registered gate also executes the real-time extension against the
    # same linked object. It inherits the pipeline's already-admitted --rustc.
    from test_neuron_real_time_credit_abi import run as run_real_time
    real_time = {}
    run_real_time(args, real_time)
    report["real_time_extension"] = real_time
    report["inputs"].update(real_time["inputs"])
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
    report["total_native_calls"] = report["native_calls"] + real_time["native_calls"]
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
    report = {"schema": "codex.hia.neuron-temporal-credit-abi.v1", "passed": False,
              "semantic_reference": "Exact frozen 82-tree Rust temporal and shared numeric blocks",
              "workspace_contract": "v1 canonical workspace length is zero",
              "product_runtime_qualification": False, "skipped": 0, "retries": 0}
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
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
