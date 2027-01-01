#!/usr/bin/env python3
"""Compare both native event-batch symbols against the exact original Rust method."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import threading
import time

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires enabled Python assertions")

from event_buffer_batch_oracle import compile_original
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
U64 = (1 << 64) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cases():
    result = []
    sequences = [([], 1), ([1], 2), ([2, 3], 4),
                 ([9, 2, 9, 1, U64, U64], U64), ([U64] * 3, U64),
                 (list(range(1, 4097)), 4097)]
    for cursors, counter in sequences:
        for after in [0, 1, 2, 3, 99, U64 - 2, U64 - 1, U64]:
            for limit in [0, 1, 2, 256, 4096, U64]:
                result.append((counter, after, limit, tuple(cursors)))
    rng = random.Random(0x4556454E54424154)
    for _ in range(512):
        cursors = tuple(rng.choice([0, 1, U64, rng.getrandbits(64)])
                        for _ in range(rng.randrange(33)))
        result.append((rng.getrandbits(64), rng.getrandbits(64),
                       rng.choice([0, 1, 2, U64, rng.randrange(33)]), cursors))
    return result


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
        assert bytes(self.raw) == self.before[:33] + expected + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, code, expected, label, capacity, workspace=b""):
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                               work.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        record = {"label": label, "source_hex": raw.hex(), "workspace_hex": workspace.hex(),
                  "capacity": capacity, "code": actual, "expected_code": code,
                  "output_hex": body.hex()}
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/")[0]] += 1
        assert actual == code, record
        source.verify(raw)
        work.verify(workspace)
        output.verify(output.data if expected is None else expected + output.data[len(expected):])


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    captured = [Path(__file__), HERE / "event_buffer_batch_oracle.py",
                HERE / "fixtures/event_buffer_batch/original_event_buffer.rs",
                HERE.parent / "event_buffer_batch.hepta",
                HERE.parent / "event_buffer_batch.buffer_contract.json"]
    captured += [ROOT / path for path in (
        "codex-rs/hepta-agentd/src/event_buffer.rs",
        "codex-rs/hepta-agentd/src/event_buffer_native.rs",
        "codex-rs/hepta-agentd/src/event_buffer_native_tests.rs",
        "codex-rs/hepta-agentd/src/event_buffer_route_tests.rs",
        "codex-rs/hepta-agentd/src/state_control.rs",
        "codex-rs/hepta-agentd/src/state_isolation_tests.rs",
        "codex-rs/hepta-agentd/Cargo.toml",
        "codex-rs/utils/hia-native/src/event_buffer_batch.rs",
        "codex-rs/utils/hia-native/src/lib.rs",
        "codex-rs/utils/hia-native/build.rs",
        "codex-rs/utils/hia-native/Cargo.toml",
    )]
    for path in captured:
        report["inputs"][str(path.resolve())] = sha(path)
    rows = cases()
    oracle = compile_original(work, args.rustc, report)
    request, answer = work / "original-input.txt", work / "original-output.txt"
    request.write_text("".join(" ".join(map(str, [counter, after, limit, len(cursors), *cursors]))
                              + "\n" for counter, after, limit, cursors in rows))
    with request.open("rb") as inp, answer.open("xb") as out, (work / "original.stderr").open("xb") as err:
        result = subprocess.run([str(oracle)], stdin=inp, stdout=out, stderr=err, timeout=60)
    assert result.returncode == 0
    answers = [tuple(map(int, line.split())) for line in answer.read_text().splitlines()]
    assert len(answers) == len(rows)
    raws, replies = [], []
    for (counter, after, limit, cursors), row in zip(rows, answers):
        assert len(row) >= 5 and len(row) == 5 + row[4]
        raw = struct.pack("<8Q", 1, counter, after, limit, len(cursors), 0, 0, 0)
        raw += struct.pack(f"<{len(cursors)}Q", *cursors)
        prefix = struct.pack("<8Q", 1, *row[:4], row[4], 0, 0)
        replies.append(prefix + struct.pack(f"<{row[4]}Q", *row[5:]) + raw)
        raws.append(raw)
    report.update(original_cases=len(rows), original_input_sha256=sha(request),
                  original_output_sha256=sha(answer), native_symbols=[])
    sample = rows.index((U64, U64 - 2, 2, (U64, U64, U64)))
    raw, expected = raws[sample], replies[sample]
    malformed = [(f"length-{size}", raw[:size]) for size in range(64)]
    malformed += [("short-body", raw[:-1]), ("extra-body", raw + b"\0")]
    for word, values in [(0, [0, 2]), (4, [4097, U64]), (5, [1, U64]),
                         (6, [1, U64]), (7, [1, U64])]:
        for value in values:
            changed = bytearray(raw)
            struct.pack_into("<Q", changed, word * 8, value)
            malformed.append((f"word-{word}-{value}", bytes(changed)))
    for filename, symbol in [("event_buffer_batch.so", "f0"),
                             ("libcodex_hia_event_buffer_batch.so", "codex_hia_event_buffer_batch")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for index, (source, reply) in enumerate(zip(raws, replies)):
                probe.call(source, len(reply), reply, f"original/{index}", len(reply) + 17)
            for capacity in range(len(expected)):
                probe.call(raw, SHORT, None, f"short/{capacity}", capacity)
            for capacity in [len(expected), len(expected) + 1, len(expected) + 37]:
                probe.call(raw, len(expected), expected, f"tail/{capacity}", capacity)
            for label, source in malformed:
                for capacity in [0, len(expected) - 1, len(expected), len(expected) + 17]:
                    probe.call(source, INVALID, None, f"invalid/{label}/{capacity}", capacity)
            for size in [1, 8, 33]:
                for capacity in [0, len(expected) - 1, len(expected) + 17]:
                    probe.call(raw, INVALID, None, f"workspace/{size}/{capacity}",
                               capacity, bytes([0x57]) * size)
            def concurrent(index):
                pick = index * 71 % len(rows)
                probe.call(raws[pick], len(replies[pick]), replies[pick],
                           f"concurrent/{index}", len(replies[pick]) + 17)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(64)))
        report["native_symbols"].append({"filename": filename, "symbol": symbol,
            "counts": dict(probe.counts), "transcript": str(transcript),
            "transcript_bytes": transcript.stat().st_size, "transcript_sha256": sha(transcript)})
    report["native_calls"] = sum(sum(item["counts"].values()) for item in report["native_symbols"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    report = {"schema": "codex.hia.event-buffer-batch-abi.v1", "passed": False,
              "product_runtime_qualification": False, "skipped": 0, "retries": 0}
    started = time.monotonic()
    try:
        run(args, report)
    except BaseException as error:
        report["passed"] = False
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["inputs_unchanged"] = bool(report.get("inputs")) and recheck_inputs(report)
        if not report["inputs_unchanged"]:
            report["passed"] = False
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        if not report["inputs_unchanged"] and sys.exc_info()[0] is None:
            raise RuntimeError("event-batch inputs changed before gate completion")
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
