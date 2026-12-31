#!/usr/bin/env python3
"""Both arithmetic exports against complete unchanged original Rust Timestamp/Duration results."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys
import threading

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires Python assertions; run without -O or PYTHONOPTIMIZE")

from test_automation_interval_math_abi import Guard

INVALID = (1 << 32) - 1
SHORT = INVALID - 1
REQUEST_BYTES = 64
REPLY_BYTES = 72
U64_MAX = (1 << 64) - 1


def identity(path):
    path = Path(path)
    metadata = path.lstat()
    assert stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1, str(path)
    data = path.read_bytes()
    assert len(data) == metadata.st_size
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


class FrameStore:
    """Retain each entire source frame once; every call references its exact bytes."""

    def __init__(self, root):
        self.root = root
        root.mkdir()
        self.lock = threading.Lock()
        self.rows = {}

    def add(self, data):
        digest = hashlib.sha256(data).hexdigest()
        with self.lock:
            if digest not in self.rows:
                path = self.root / (digest + ".bin")
                with path.open("xb") as stream:
                    stream.write(data)
                row = identity(path)
                assert row["bytes"] == len(data) and row["sha256"] == digest
                self.rows[digest] = row
            else:
                assert self.rows[digest]["bytes"] == len(data)
            return dict(self.rows[digest])

    def finish(self):
        expected_names = {digest + ".bin" for digest in self.rows}
        assert {path.name for path in self.root.iterdir()} == expected_names
        rows = []
        for digest in sorted(self.rows):
            row = self.rows[digest]
            assert identity(row["path"]) == row
            rows.append(row)
        manifest = self.root.with_name(self.root.name + ".json")
        with manifest.open("x", encoding="utf-8") as stream:
            json.dump(dict(schema="codex.hia.timestamp-arithmetic-frames.v1",
                           complete_frames_retained=True, files=rows),
                      stream, indent=2, sort_keys=True)
            stream.write("\n")
        return dict(manifest=identity(manifest), files=rows,
                    unique_frames=len(rows), bytes=sum(row["bytes"] for row in rows),
                    complete_frame_inventory_unchanged=True)


def frame_bytes(operation, seconds, nanos, right_seconds, right_fraction):
    return struct.pack("<8Q", 1, operation, seconds & U64_MAX, nanos,
                       right_seconds & U64_MAX, right_fraction & U64_MAX, 0, 0)


def reference_cases(inputs, original):
    values = []
    identifiers = set()
    kinds = Counter()
    with inputs.open("r", encoding="ascii") as source, original.open("rb") as answers:
        for line in source:
            parts = line.rstrip("\n").split("\t")
            assert len(parts) == 6 and parts[0] not in identifiers
            identifier = parts[0]
            identifiers.add(identifier)
            operation, seconds, nanos, right_seconds, right_fraction = map(int, parts[1:])
            assert operation in (1, 2, 3)
            assert -(1 << 63) <= seconds < (1 << 63) and 0 <= nanos < (1 << 32)
            assert -(1 << 63) <= right_seconds < (1 << 63)
            if operation == 3:
                assert 0 <= right_fraction < (1 << 32)
            else:
                assert -1_000_000_000 < right_fraction < 1_000_000_000
            frame = frame_bytes(operation, seconds, nanos, right_seconds, right_fraction)
            reply = answers.read(REPLY_BYTES)
            assert len(reply) == REPLY_BYTES
            words = struct.unpack("<9Q", reply)
            assert words[:2] == (1, operation) and words[2] in (0, 1)
            assert words[5:] == (seconds & U64_MAX, nanos,
                                 right_seconds & U64_MAX, right_fraction & U64_MAX)
            if words[2] == 0:
                assert operation in (1, 2) and words[3:5] == (0, 0)
            if operation == 3:
                assert words[2] == 1
            kinds[words[2]] += 1
            values.append((frame, reply, identifier))
        assert answers.read(1) == b""
    assert values and set(kinds) == {0, 1}
    return values, dict(kinds)


class ObservedExport:
    def __init__(self, path, symbol, output, frames):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.output = output
        self.frames = frames
        self.lock = threading.Lock()
        self.attempted = Counter()
        self.verified = Counter()

    def call(self, source_bytes, expected_code, expected_reply, label,
             capacity=REPLY_BYTES, workspace=b"", declared=None):
        assert type(capacity) is int and capacity >= 0
        source_record = self.frames.add(source_bytes)
        source = Guard(source_bytes)
        output = Guard(b"\x6d" * capacity)
        scratch = Guard(workspace)
        lengths = (len(source_bytes), capacity, len(workspace)) if declared is None else declared
        assert len(lengths) == 3
        assert all(type(length) is int and 0 <= length <= U64_MAX for length in lengths)
        category = label.split("/", 1)[0]
        with self.lock:
            self.attempted[category] += 1
        code = self.function(source.pointer, lengths[0], output.pointer, lengths[1],
                             scratch.pointer, lengths[2])
        body = bytes(output.raw)[33:33 + capacity]
        row = dict(label=label, symbol=self.symbol, source=source_record,
                   workspace_hex=workspace.hex(), capacity=capacity,
                   declared_lengths=list(lengths), actual_lengths=[len(source_bytes), capacity, len(workspace)],
                   returned=code, expected_status=expected_code, output_hex=body.hex(),
                   expected_reply_hex=expected_reply.hex())
        with self.lock:
            self.output.write(json.dumps(row, sort_keys=True) + "\n")
        assert code == expected_code, row
        source.verify(source_bytes)
        scratch.verify(workspace)
        if expected_code == REPLY_BYTES:
            assert capacity >= REPLY_BYTES and len(expected_reply) == REPLY_BYTES
            assert body[:REPLY_BYTES] == expected_reply, row
            output.verify(expected_reply + output.data[REPLY_BYTES:])
        else:
            assert expected_code in (SHORT, INVALID) and expected_reply == b""
            output.verify(output.data)
        with self.lock:
            self.verified[category] += 1


def malformed_frames():
    source = frame_bytes(1, 0, 0, 0, 0)
    for end in range(REQUEST_BYTES):
        yield "truncated/" + str(end), source[:end]
    mutations = [(0, n) for n in (0, 2, U64_MAX)]
    mutations += [(8, n) for n in (0, 4, U64_MAX)]
    mutations += [(offset, n) for offset in (48, 56) for n in (1, U64_MAX)]
    mutations += [(16, n & U64_MAX) for n in (
        -8_334_601_228_801, 8_210_266_876_800, -(1 << 63), (1 << 63) - 1)]
    mutations += [(24, n) for n in (1_000_000_000, 2_000_000_000, 1 << 32, U64_MAX)]
    mutations += [(40, n & U64_MAX) for n in (
        -1_000_000_000, 1_000_000_000, -(1 << 63), (1 << 63) - 1)]
    for offset, word in mutations:
        changed = bytearray(source)
        struct.pack_into("<Q", changed, offset, word)
        yield f"word/{offset}/{word}", bytes(changed)
    for operation in (1, 2):
        for seconds, fraction in ((1, -1), (-1, 1)):
            yield f"duration-sign/{operation}/{seconds}", frame_bytes(
                operation, 0, 0, seconds, fraction)
    for seconds in (-8_334_601_228_801, 8_210_266_876_800, -(1 << 63), (1 << 63) - 1):
        yield f"right-range/{seconds}", frame_bytes(3, 0, 0, seconds, 0)
    for nanos in (1_000_000_000, 2_000_000_000, 1 << 32, U64_MAX):
        yield f"right-fraction/{nanos}", frame_bytes(3, 0, 0, 0, nanos)
    for suffix in (b"\0", b"tail", b"\0" * 8):
        yield "trailing/" + str(len(suffix)), source + suffix


def run(directory, inputs, original, output_path):
    output_path = Path(output_path).resolve()
    assert output_path.parent.is_dir() and not output_path.exists()
    streams = []
    probes = []
    frames = None
    held = {}
    failure = None
    report = dict(schema="codex.hia.timestamp-arithmetic-raw.v1", passed=False,
                  semantic_reference="Complete unchanged original Timestamp/Duration crate and its actual checked_add, checked_sub and signed_duration_since results; no Python arithmetic oracle.",
                  original_rust_arithmetic_cases=0, symbols=[], native_calls=0,
                  skipped=0, retries=0, owner_qualification_claimed=False)
    try:
        paths = [inputs, original, Path(__file__).resolve(),
                 Path(sys.modules[Guard.__module__].__file__).resolve(),
                 directory / "timestamp_arithmetic.so",
                 directory / "libcodex_hia_timestamp_arithmetic.so"]
        for path in paths:
            row = identity(path)
            assert row["path"] not in held
            held[row["path"]] = row
        report["inputs"] = dict(held)
        values, kinds = reference_cases(inputs, original)
        report["original_rust_arithmetic_cases"] = len(values)
        report["original_presence_counts"] = kinds
        assert all(len(row[0]) == REQUEST_BYTES for row in values)
        report["fixed_request_bytes"] = REQUEST_BYTES
        frames = FrameStore(output_path.with_name(output_path.stem + "-frames"))
        for name, symbol in (("timestamp_arithmetic.so", "f0"),
                             ("libcodex_hia_timestamp_arithmetic.so", "codex_hia_timestamp_arithmetic")):
            transcript = output_path.with_name(output_path.stem + "-" + symbol + ".jsonl")
            stream = transcript.open("x", encoding="utf-8")
            streams.append((transcript, stream))
            probe = ObservedExport(directory / name, symbol, stream, frames)
            probe.transcript = transcript
            probes.append(probe)
        for source, reply, identifier in values:
            for probe in probes:
                probe.call(source, REPLY_BYTES, reply, "original-rust/" + identifier)

        for operation, presence in ((1, 0), (1, 1), (2, 0), (2, 1), (3, 1)):
            source, reply, _ = next(row for row in values
                                    if struct.unpack("<9Q", row[1])[1:3] == (operation, presence))
            for capacity in range(REPLY_BYTES):
                for probe in probes:
                    probe.call(source, SHORT, b"",
                               f"short-output/{operation}/{presence}/{capacity}", capacity)
            for capacity in (REPLY_BYTES, REPLY_BYTES + 1, REPLY_BYTES + 17, REPLY_BYTES + 129):
                for probe in probes:
                    probe.call(source, REPLY_BYTES, reply,
                               f"output-tail/{operation}/{presence}/{capacity}", capacity)
        for probe in probes:
            probe.call(source, REPLY_BYTES, reply, "maximum-output/1048576", 1_048_576)
        malformed = list(malformed_frames())
        report["malformed_source_cases"] = len(malformed)
        for label, raw in malformed:
            for capacity in (0, REPLY_BYTES - 1, REPLY_BYTES, REPLY_BYTES + 17):
                for probe in probes:
                    probe.call(raw, INVALID, b"", "malformed/" + label + "/" + str(capacity), capacity)
        for size in (1, 8, 33):
            for capacity in (0, REPLY_BYTES - 1, REPLY_BYTES, REPLY_BYTES + 17):
                for probe in probes:
                    probe.call(source, INVALID, b"", f"workspace/{size}/{capacity}",
                               capacity, b"W" * size)
        extent_source = frame_bytes(1, 0, 0, 0, 0)
        for buffer in range(3):
            for value in (1_048_577, 1 << 63, U64_MAX):
                lengths = [len(extent_source), REPLY_BYTES, 0]
                lengths[buffer] = value
                for probe in probes:
                    probe.call(extent_source, INVALID, b"", f"declared-extent/{buffer}/{value}",
                               declared=lengths)
        report["out_of_range_extents_used_only_small_live_guarded_allocations"] = True

        def concurrent(index):
            raw, expected, _ = values[index * 619 % len(values)]
            for probe in probes:
                probe.call(raw, REPLY_BYTES, expected, "concurrent/" + str(index))

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(concurrent, range(256)))
        report["concurrent_calls_per_symbol"] = 256
        report["passed"] = True
    except BaseException as error:
        failure = error
        report["error"] = f"{type(error).__name__}: {error}"
        report["passed"] = False
    finally:
        final_errors = []
        for path, stream in streams:
            try:
                stream.flush()
                stream.close()
            except BaseException as error:
                final_errors.append(f"transcript {path}: {type(error).__name__}: {error}")
        for probe in probes:
            try:
                row = dict(symbol=probe.symbol, attempted=dict(probe.attempted),
                           verified=dict(probe.verified), transcript=identity(probe.transcript))
                report["symbols"].append(row)
                assert row["attempted"] == row["verified"], row
            except BaseException as error:
                final_errors.append(f"symbol {probe.symbol}: {type(error).__name__}: {error}")
        try:
            report["all_transcripts"] = [identity(path) for path, _ in streams]
            report["native_calls"] = sum(sum(row["verified"].values()) for row in report["symbols"])
            report["native_attempts_observed"] = sum(sum(row["attempted"].values()) for row in report["symbols"])
            if frames is not None:
                report["source_evidence"] = frames.finish()
            for path, expected in held.items():
                assert identity(path) == expected, path
            report["inputs_unchanged"] = True
        except BaseException as error:
            final_errors.append(f"final inputs: {type(error).__name__}: {error}")
        if final_errors:
            report["passed"] = False
            report["finally_errors"] = final_errors
            if failure is None:
                failure = AssertionError(final_errors)
        with output_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    assert report["passed"]
    return report


if __name__ == "__main__":
    assert len(sys.argv) == 5
    report = run(Path(sys.argv[1]).resolve(strict=True),
                 Path(sys.argv[2]).resolve(strict=True), Path(sys.argv[3]).resolve(strict=True),
                 Path(sys.argv[4]))
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"],
                      "original_rust_arithmetic_cases": report["original_rust_arithmetic_cases"],
                      "source_evidence_manifest": report["source_evidence"]["manifest"]}))
