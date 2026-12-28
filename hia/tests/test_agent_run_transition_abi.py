#!/usr/bin/env python3
"""Compare dispatch and terminal replies with exact frozen original owner methods."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import threading
import time

from agent_run_transition_oracle import compile_original
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cases():
    rows = []
    times = [0, 1, 2, 3000, U64 - 1, U64]
    for phase, revision, expected, deadline, now in itertools.product(
            range(8), [0, 1, 9, U64 - 1, U64], [0, 1, 9, U64 - 1, U64], times, times):
        rows.append((1, 0, phase, revision, expected, deadline, now, 0, 0, 0, 0, 0))
    for phase, revision, expected, target, observed in itertools.product(
            range(8), [0, 1, 9, U64 - 1, U64], [0, 1, 9, U64 - 1, U64], range(8), range(2)):
        rows.append((1, 1, phase, revision, expected, 0, 0, target, observed, 0, 0, 0))
    rng = random.Random(0x4147454E54545241)
    for _ in range(2048):
        op, phase, revision = rng.randrange(2), rng.randrange(8), rng.getrandbits(64)
        expected = rng.choice([revision, 0, U64, rng.getrandbits(64)])
        now = rng.getrandbits(64)
        rows.append((1, op, phase, revision, expected,
                     rng.choice([0, now, min(U64, now + 1), U64]) if op == 0 else 0,
                     now if op == 0 else 0, rng.randrange(8) if op else 0,
                     rng.randrange(2) if op else 0, 0, 0, 0))
    return list(dict.fromkeys(rows))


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


def final_state(words, reply):
    assert len(reply) == 160 and reply[64:] == struct.pack("<12Q", *words)
    version, status, phase, revision, ack_action, r0, r1, r2 = struct.unpack("<8Q", reply[:64])
    assert version == 1 and r0 == r1 == r2 == 0 and status <= 7 and phase <= 7 and ack_action <= 1
    return status, phase, revision, ack_action


class Probe:
    def __init__(self, path, symbol, stream):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream = stream
        self.lock = threading.Lock()
        self.counts = Counter()

    def call(self, raw, code, answer, label, capacity=160, workspace=b""):
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        record = {"label": label, "request_hex": raw.hex(), "capacity": capacity,
                  "workspace_bytes": len(workspace), "actual_code": actual, "expected_code": code,
                  "output_hex": body.hex()}
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == code, record
        source.verify(raw)
        work.verify(workspace)
        if answer is None:
            output.verify(output.data)
        else:
            assert final_state(struct.unpack("<12Q", raw), body[:160]) == answer, record
            output.verify(body[:160] + output.data[160:])


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    paths = [Path(__file__), HERE / "agent_run_transition_oracle.py",
             HERE.parent / "agent_run_transition.hepta",
             HERE / "test_network_host_abi.py"]
    paths += list((HERE / "fixtures/agent_run_transition").iterdir())
    paths += [HERE / "fixtures/agent_run_deadline/lane_b_runtime.rs.txt"]
    for path in paths:
        if path.is_file():
            report["inputs"][str(path.resolve())] = sha(path)
    rows = cases()
    oracle = compile_original(work, args.rustc, report)
    inp = work / "original-input.txt"
    out = work / "original-output.txt"
    inp.write_text("".join(" ".join(map(str, row)) + "\n" for row in rows))
    with inp.open("rb") as source, out.open("xb") as dest, (work / "oracle.stderr").open("xb") as err:
        completed = subprocess.run([str(oracle)], stdin=source, stdout=dest, stderr=err, timeout=60)
    assert completed.returncode == 0
    answers = [tuple(map(int, line.split())) for line in out.read_text().splitlines()]
    assert len(answers) == len(rows) and all(len(a) == 4 for a in answers)
    statuses = Counter(answer[0] for answer in answers)
    assert set(statuses) == set(range(8))
    report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                  oracle_input_sha256=sha(inp), oracle_output_sha256=sha(out))
    raws = [struct.pack("<12Q", *row) for row in rows]
    sample = rows.index((1, 0, 1, 1, 1, 2, 0, 0, 0, 0, 0, 0))
    malformed = [(f"length-{n}", raws[sample][:n] + bytes(max(0, n - 96)))
                 for n in list(range(96)) + [97, 104, 160]]
    for index, values in [(0, [0, 2, U64]), (1, [2, U64]), (2, [8, U64]),
                           (7, [8, U64]), (8, [2, U64]), (9, [1, U64]),
                           (10, [1, U64]), (11, [1, U64])]:
        for value in values:
            words = list(rows[sample]); words[index] = value
            malformed.append((f"word-{index}-{value}", struct.pack("<12Q", *words)))
    for index in [7, 8]:
        words = list(rows[sample]); words[index] = 1
        malformed.append((f"noncanonical-mark-{index}", struct.pack("<12Q", *words)))
    for index in [5, 6]:
        words = [1, 1, 2, 1, 1, 0, 0, 5, 1, 0, 0, 0]; words[index] = 1
        malformed.append((f"noncanonical-terminal-{index}", struct.pack("<12Q", *words)))
    report["native_symbols"] = []
    for filename, symbol in [("agent_run_transition.so", "f0"),
                             ("libcodex_hia_agent_run_transition.so", "codex_hia_agent_run_transition")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for index, (raw, answer) in enumerate(zip(raws, answers)):
                probe.call(raw, 160, answer, f"oracle/{index}")
            for capacity in range(160):
                probe.call(raws[sample], SHORT, None, f"capacity/{capacity}", capacity)
            for capacity in [161, 192, 257]:
                probe.call(raws[sample], 160, answers[sample], f"capacity/{capacity}", capacity)
            for label, raw in malformed:
                for capacity in [0, 159, 160, 191]:
                    probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity)
            for size in [1, 8, 33]:
                for capacity in [0, 159, 160, 191]:
                    probe.call(raws[sample], INVALID, None, f"workspace/{size}-{capacity}",
                               capacity, bytes([0x57]) * size)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(raws[chosen], 160, answers[chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({"filename": filename, "symbol": symbol,
            "counts": dict(probe.counts), "transcript": str(transcript),
            "transcript_bytes": transcript.stat().st_size, "transcript_sha256": sha(transcript)})
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(x["counts"].values()) for x in report["native_symbols"])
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
    report = {"schema": "codex.hia.agent-run-transition-abi.v1", "passed": False,
              "semantic_reference": "Exact frozen b976 Rust owner methods and partial-error state",
              "product_runtime_qualification": False, "skipped": 0, "retries": 0}
    try:
        run(args, report)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as output:
            json.dump(report, output, indent=2, sort_keys=True); output.write("\n")
    print(json.dumps({k: report[k] for k in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
