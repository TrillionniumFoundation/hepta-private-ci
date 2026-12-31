#!/usr/bin/env python3
"""Both lookup exports against full, unchanged original Rust selection answers."""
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
REPLY_BYTES = 64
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
            json.dump(dict(schema="codex.hia.model-metadata-lookup-frames.v1",
                           complete_frames_retained=True, files=rows),
                      stream, indent=2, sort_keys=True)
            stream.write("\n")
        return dict(manifest=identity(manifest), files=rows,
                    unique_frames=len(rows), bytes=sum(row["bytes"] for row in rows),
                    complete_frame_inventory_unchanged=True)


def frame_bytes(query, slugs):
    assert isinstance(query, bytes)
    assert len(query) <= U64_MAX and len(slugs) <= U64_MAX
    parts = [struct.pack("<4Q", 1, len(slugs), len(query), 0), query]
    for slug in slugs:
        assert isinstance(slug, bytes) and len(slug) <= U64_MAX
        parts.extend((struct.pack("<Q", len(slug)), slug))
    frame = b"".join(parts)
    assert len(frame) <= sys.maxsize
    return frame


def reference_cases(inputs, original):
    values = []
    identifiers = set()
    kinds = Counter()
    with inputs.open("rb") as source, original.open("rb") as output:
        for raw_case, raw_answer in zip(source, output, strict=True):
            case, answer = json.loads(raw_case), json.loads(raw_answer)
            identifier = case["id"]
            assert isinstance(identifier, str) and identifier not in identifiers
            identifiers.add(identifier)
            assert answer["id"] == identifier
            assert answer["candidates_unchanged"] is True
            assert answer["config_unchanged"] is True
            query = case["query"]
            candidates = case["candidates"]
            assert isinstance(query, str) and isinstance(candidates, list)
            assert all(isinstance(row, dict) and isinstance(row["slug"], str)
                       for row in candidates)
            raw_query = query.encode("utf-8")
            slugs = [row["slug"].encode("utf-8") for row in candidates]
            frame = frame_bytes(raw_query, slugs)
            words = answer["selection"]["reply_words"]
            assert isinstance(words, list) and len(words) == 8
            assert all(type(word) is int and 0 <= word <= U64_MAX for word in words)
            assert words[0] == 1 and words[1] in (0, 1, 2)
            assert words[4:7] == [len(raw_query), len(slugs), len(frame)]
            if words[1] == 0:
                assert words[2:4] == [U64_MAX, 0] and words[7] == 0
            else:
                assert words[2] < len(slugs)
                assert words[3] == len(slugs[words[2]])
                assert words[7] <= len(raw_query)
                if words[1] == 1:
                    assert words[7] == 0
            kinds[words[1]] += 1
            values.append((frame, struct.pack("<8Q", *words), identifier))
    assert values and set(kinds) == {0, 1, 2}, kinds
    assert any(len(row[0]) > 1_048_576 for row in values)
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
    source = frame_bytes(b"x", [b"x", b"yz"])
    for end in range(len(source)):
        yield "truncated/" + str(end), source[:end]
    for offset, word in ((0, 0), (0, 2), (0, U64_MAX), (8, 0), (8, U64_MAX),
                         (16, U64_MAX), (24, 1), (24, U64_MAX),
                         (33, U64_MAX), (33, len(source))):
        changed = bytearray(source)
        struct.pack_into("<Q", changed, offset, word)
        yield f"word/{offset}/{word}", bytes(changed)
    for suffix in (b"\0", b"tail", b"\0" * 8):
        yield "trailing/" + str(len(suffix)), source + suffix
    invalid_utf8 = (
        b"\x80", b"\xc0\x80", b"\xc1\xbf", b"\xc2",
        b"\xe0\x80\x80", b"\xed\xa0\x80", b"\xf0\x80\x80\x80",
        b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xf0\x90\x80",
        b"\xc2\x7f", b"\xe1\x80\xff", b"\xf1\x80\x80\x7f",
    )
    for index, value in enumerate(invalid_utf8):
        yield f"utf8-query/{index}", frame_bytes(value, [])
        yield f"utf8-candidate/{index}", frame_bytes(b"x", [value])
        # A valid early matching record must not hide a malformed later record.
        yield f"utf8-later-record/{index}", frame_bytes(b"x", [b"x", value])


def run(directory, inputs, original, output_path):
    output_path = Path(output_path).resolve()
    assert output_path.parent.is_dir() and not output_path.exists()
    streams = []
    probes = []
    frames = None
    held = {}
    failure = None
    report = dict(schema="codex.hia.model-metadata-lookup-raw.v1", passed=False,
                  semantic_reference="Full original Rust manager helpers and complete ModelInfo construction; no Python selection oracle.",
                  original_rust_lookup_cases=0, symbols=[], native_calls=0,
                  skipped=0, retries=0, owner_qualification_claimed=False)
    try:
        paths = [inputs, original, Path(__file__).resolve(),
                 Path(sys.modules[Guard.__module__].__file__).resolve(),
                 directory / "model_metadata_lookup.so",
                 directory / "libcodex_hia_model_metadata_lookup.so"]
        for path in paths:
            row = identity(path)
            assert row["path"] not in held
            held[row["path"]] = row
        report["inputs"] = dict(held)
        values, kinds = reference_cases(inputs, original)
        report["original_rust_lookup_cases"] = len(values)
        report["original_selection_kinds"] = kinds
        report["original_frame_bytes"] = [len(row[0]) for row in values]
        report["actual_frames_over_one_mebibyte"] = sum(
            len(row[0]) > 1_048_576 for row in values)
        frames = FrameStore(output_path.with_name(output_path.stem + "-frames"))
        for name, symbol in (("model_metadata_lookup.so", "f0"),
                             ("libcodex_hia_model_metadata_lookup.so", "codex_hia_model_metadata_lookup")):
            transcript = output_path.with_name(output_path.stem + "-" + symbol + ".jsonl")
            stream = transcript.open("x", encoding="utf-8")
            streams.append((transcript, stream))
            probe = ObservedExport(directory / name, symbol, stream, frames)
            probe.transcript = transcript
            probes.append(probe)
        for source, reply, identifier in values:
            for probe in probes:
                probe.call(source, REPLY_BYTES, reply, "original-rust/" + identifier)

        source, reply, _ = min(values, key=lambda row: len(row[0]))
        for capacity in range(REPLY_BYTES):
            for probe in probes:
                probe.call(source, SHORT, b"", "short-output/" + str(capacity), capacity)
        for capacity in (REPLY_BYTES, REPLY_BYTES + 1, REPLY_BYTES + 17, REPLY_BYTES + 129):
            for probe in probes:
                probe.call(source, REPLY_BYTES, reply, "output-tail/" + str(capacity), capacity)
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
        extent_source = frame_bytes(b"", [])
        for buffer in range(3):
            for value in (1 << 63, U64_MAX):
                lengths = [len(extent_source), REPLY_BYTES, 0]
                lengths[buffer] = value
                for probe in probes:
                    probe.call(extent_source, INVALID, b"", f"declared-extent/{buffer}/{value}",
                               declared=lengths)
        report["out_of_range_extents_used_only_small_live_guarded_allocations"] = True

        def concurrent(index):
            raw, expected, _ = values[index * 17 % len(values)]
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
                      "original_rust_lookup_cases": report["original_rust_lookup_cases"],
                      "source_evidence_manifest": report["source_evidence"]["manifest"]}))
