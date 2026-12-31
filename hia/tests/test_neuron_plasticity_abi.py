#!/usr/bin/env python3
"""Original Rust numerical differential plus the canonical four-operation ABI."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import threading
import time

from neuron_plasticity_cases import L1, Q, U64, globals_, groups, histories, oracle_rows
from neuron_plasticity_oracle import compile_original
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def words(*values):
    return struct.pack("<" + "Q" * len(values), *(value & U64 for value in values))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = (ctypes.c_ubyte * (33 + len(data) + 49))()
        ctypes.memset(self.raw, 0xA5, len(self.raw))
        if data:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, data, len(data))
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = bytes(self.raw)

    def verify(self, expected):
        assert bytes(self.raw) == self.before[:33] + bytes(expected) + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, path, symbol, stream):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream = stream
        self.lock = threading.Lock()
        self.counts = Counter()

    def call(self, raw, expected, label, capacity=None, status=None, workspace=b"", declared=None):
        capacity = len(expected) if capacity is None else capacity
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        lengths = (len(raw), capacity, len(workspace)) if declared is None else declared
        actual = self.function(source.pointer, lengths[0], output.pointer, lengths[1],
                               work.pointer, lengths[2])
        wanted = len(expected) if status is None else status
        body = bytes(output.raw)[33:33 + capacity]
        record = {"label": label, "declared_lengths": lengths,
                  "request_sha256": hashlib.sha256(raw).hexdigest(),
                  "actual_code": actual, "expected_code": wanted,
                  "output_sha256": hashlib.sha256(body).hexdigest()}
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == wanted, record
        source.verify(raw)
        work.verify(workspace)
        output.verify(output.data if expected is None else expected + output.data[len(expected):])
        return body[:len(expected)] if expected is not None else body


def history_frame(history, index, sums):
    count = len(history)
    dimension = len(history[0][1]) if count else 0
    framed = dimension if 1 <= dimension <= 256 else 0
    digest, values = history[index] if count else (0, [])
    sample = values if len(values) == dimension else [0] * framed
    return (words(1, 1, dimension, count, index, len(values), 0, 0)
            + bytes([digest]) * 32 + words(*sums) + words(*sample[:framed]))


def history_probe(probe, history, answer, label):
    count = len(history)
    dimension = len(history[0][1]) if count else 0
    framed = dimension if 1 <= dimension <= 256 else 0
    sums = [0] * framed
    for index in range(max(1, count)):
        digest, values = history[index] if count else (0, [])
        if not 1 <= count <= 1024:
            status = 1
        elif not 1 <= dimension <= 256:
            status = 2
        elif not digest:
            status = 3
        elif len(values) != dimension:
            status = 4
        elif any(abs(value) > L1 for value in values) or sum(map(abs, values)) > L1:
            status = 5
        else:
            status = 0
        successor = [a + b for a, b in zip(sums, values)] if status == 0 else [0] * framed
        expected = words(1, 1, status, framed, *successor)
        probe.call(history_frame(history, index, sums), expected, f"{label}/sample-{index}")
        if status:
            assert answer == [status], (label, status, answer)
            return
        sums = successor
    expected = words(1, 2, 0, framed, *answer[1:])
    assert answer[0] == 0
    probe.call(words(1, 2, dimension, count, count, 0, 0, 0, *sums),
               expected, f"{label}/mean")


def group_frame(case):
    eligibility, modulator, ep, mp, learning, cap = case
    return words(1, 3, len(eligibility), len(modulator), learning, cap, 0, 0,
                 *eligibility, *modulator, *ep, *mp)


def malformed():
    h = words(1, 1, 2, 2, 1, 2, 0, 0) + bytes([1]) * 32 + words(1, -1, Q, -Q)
    mean = words(1, 2, 2, 2, 2, 0, 0, 0, 4 * Q, -4 * Q)
    group = group_frame(([L1, 0], [Q, -Q], [Q, 0], [Q, 0], Q, L1))
    glob = words(1, 4, 2, Q, L1, -L1)
    samples = [(h, 48), (mean, 48), (group, 64), (glob, 48)]
    for op, (sample, size) in enumerate(samples, 1):
        for length in list(range(len(sample))) + [len(sample) + 1, len(sample) + 8]:
            yield f"length-{op}-{length}", sample[:length] + bytes(max(0, length - len(sample)))
        changes = {0: [0, 2, U64], 1: [0, 5, U64]}
        if op == 1:
            changes.update({4: [2, U64], 6: [1, U64], 7: [1, U64],
                            12: [L1 + 1, -(1 << 63)]})
        elif op == 2:
            changes.update({4: [0, 1, 3, U64], 5: [1, U64], 6: [1, U64], 7: [1, U64],
                            8: [2 * L1 + 1, -(1 << 63)]})
        elif op == 3:
            changes.update({2: [0, 257, U64], 3: [0, 9, U64], 4: [Q + 1, U64],
                            5: [0, L1 + 1, U64], 6: [1, U64], 7: [1, U64],
                            8: [L1 + 1, -(1 << 63)], 10: [Q + 1, -(1 << 63)],
                            12: [Q + 1, -(1 << 63)], 14: [Q + 1, -(1 << 63)]})
        else:
            changes.update({2: [0, 257, U64], 3: [0, L1 + 1, U64],
                            4: [L1 + 1, -(1 << 63)]})
        for index, values in changes.items():
            for value in values:
                changed = list(struct.unpack("<" + "Q" * (len(sample) // 8), sample))
                changed[index] = value
                yield f"word-{op}-{index}-{value}", words(*changed)
    # Every component is individually in range, while the aggregate state is not.
    yield "history-total-l1", words(1, 1, 2, 2, 1, 2, 0, 0) + bytes([1]) * 32 + words(L1, 1, 0, 0)
    yield "mean-total-l1", words(1, 2, 2, 2, 2, 0, 0, 0, 2 * L1, 1)
    yield "group-eligibility-l1", words(1, 3, 2, 1, Q, L1, 0, 0, L1, 1, Q, Q, 0, Q)
    yield "group-projection-l1", words(1, 3, 2, 1, Q, L1, 0, 0, L1, 0, Q, Q, 1, Q)
    # Reserved words remain structural errors even if the history domain is invalid.
    yield "invalid-domain-reserved", words(1, 1, 0, 0, 0, 0, 1, 0) + bytes(32)
    yield "invalid-mean-domain-reserved", words(1, 2, 0, 0, 0, 1, 0, 0)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    paths = [Path(__file__), HERE / "neuron_plasticity_cases.py",
             HERE / "neuron_plasticity_oracle.py", HERE.parent / "neuron_plasticity.contract.json"]
    paths += list((HERE / "fixtures/neuron_plasticity").iterdir())
    for path in paths:
        report["inputs"][str(path.resolve())] = sha(path)
    hs, gs, gls = histories(), groups(), globals_()
    rows = oracle_rows(hs, gs, gls)
    oracle = compile_original(work, args.rustc, report)
    inp, out = work / "original-input.txt", work / "original-output.txt"
    inp.write_text("".join(" ".join(map(str, row)) + "\n" for row in rows))
    with inp.open("rb") as source, out.open("xb") as dest, (work / "oracle.stderr").open("xb") as err:
        completed = subprocess.run([str(oracle)], stdin=source, stdout=dest, stderr=err, timeout=60)
    assert completed.returncode == 0
    answers = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(answers) == len(rows) and all(isinstance(a, list) and a for a in answers)
    ha, ga, gla = answers[:len(hs)], answers[len(hs):len(hs) + len(gs)], answers[len(hs) + len(gs):]
    assert set(answer[0] for answer in ha) == set(range(6))
    report.update(original_cases=len(rows), oracle_input_sha256=sha(inp),
                  oracle_output_sha256=sha(out), original_history_cases=len(hs),
                  original_group_cases=len(gs), original_global_cases=len(gls))
    report["native_symbols"] = []
    for filename, symbol in [("neuron_plasticity.so", "f0"),
                             ("libcodex_hia_neuron_plasticity.so", "codex_hia_neuron_plasticity")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for index, (history, answer) in enumerate(zip(hs, ha)):
                history_probe(probe, history, answer, f"history-{index}")
            raws, replies = [], []
            for index, (case, answer) in enumerate(zip(gs, ga)):
                assert len(answer) == 5 and answer[0] == 0 and answer[1] in (0, 1)
                raw = group_frame(case)
                reply = words(1, 3, 0, 0, *answer[2:], answer[1])
                probe.call(raw, reply, f"group/{index}")
                raws.append(raw); replies.append(reply)
            for index, ((values, cap), answer) in enumerate(zip(gls, gla)):
                assert answer[0] == 0 and answer[1] in (0, 1) and len(answer) == len(values) + 2
                probe.call(words(1, 4, len(values), cap, *values),
                           words(1, 4, answer[1], len(values), *answer[2:]), f"global/{index}")
            samples = [
                (history_frame([(1, [1, -1])], 0, [0, 0]), words(1, 1, 0, 2, 1, -1)),
                (words(1, 2, 2, 1, 1, 0, 0, 0, 1, -1), words(1, 2, 0, 2, 1, -1)),
                (raws[0], replies[0]),
                (words(1, 4, 2, 1, L1, -L1), words(1, 4, 1, 2, 0, 0)),
                (words(1, 2, 256, 1024, 1024, 0, 0, 0, *([0] * 256)),
                 words(1, 2, 0, 256, *([0] * 256))),
                (words(1, 4, 256, 1, *([L1] * 256)), words(1, 4, 1, 256, *([0] * 256))),
            ]
            for op, (raw, reply) in enumerate(samples, 1):
                for capacity in range(len(reply)):
                    probe.call(raw, None, f"short/{op}-{capacity}", capacity, SHORT)
                for capacity in [len(reply), len(reply) + 1, len(reply) + 33, 1048576]:
                    probe.call(raw, reply, f"capacity/{op}-{capacity}", capacity)
                for size in [1, 8, 33, 1048576, 1048577, U64]:
                    probe.call(raw, None, f"workspace/{op}-{size}", len(reply), INVALID,
                               bytes([0x57]) * min(size, 33), (len(raw), len(reply), size))
                for field in range(3):
                    for size in [1048577, U64]:
                        lengths = [len(raw), len(reply), 0]; lengths[field] = size
                        probe.call(raw, None, f"oversized/{op}-{field}-{size}",
                                   len(reply), INVALID, declared=lengths)
            for label, raw in malformed():
                for capacity in [0, 31, 64, 2113]:
                    probe.call(raw, None, f"malformed/{label}-{capacity}", capacity, INVALID)
            for d, n, expected in [(0, U64, 1), (U64, 1, 2), (0, 1, 2)]:
                probe.call(words(1, 1, d, n, 0, 0, 0, 0) + bytes(32),
                           words(1, 1, expected, 0), f"domain-extreme/{d}-{n}")
            def concurrent(index):
                chosen = index * 71 % len(raws)
                probe.call(raws[chosen], replies[chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({"filename": filename, "symbol": symbol,
            "sha256": sha(directory / filename), "counts": dict(probe.counts),
            "transcript": str(transcript), "transcript_sha256": sha(transcript)})
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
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
    report = {"schema": "codex.hia.neuron-plasticity-abi.v1", "passed": False,
              "semantic_reference": "Exact frozen 89c Rust eligibility and projection arithmetic",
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
            json.dump(report, stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
