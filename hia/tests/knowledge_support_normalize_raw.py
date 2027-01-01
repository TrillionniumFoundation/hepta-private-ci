#!/usr/bin/env python3
"""Exercise both complete HIA support-normalization packet contracts."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import struct
import sys
import threading
import time
import traceback
from typing import NamedTuple

HEADER = 64
STRIDE = 256
MAX_ROWS = 50_000
MAX_SOURCE = HEADER + MAX_ROWS * STRIDE
MAX_OUTPUT = HEADER + MAX_ROWS * 8
MAX_WORKSPACE = MAX_ROWS * 16
U64_MAX = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
GUARD = b"\xb7" * 31
EXPECTED = {
    "frozen_triples": 2662,
    "stable_merge": 48,
    "permutations": 512,
    "lexical_signed": 6,
    "error_priority": 10,
    "complete_extents": 12,
    "over_limit": 20,
    "frame_extents": 644,
    "header_shape": 28,
    "row_shape": 38,
    "workspace_extent": 12,
    "output_capacity": 75,
    "semantic_after_capacity": 2,
    "concurrent": 512,
}


class Row(NamedTuple):
    identifier: bytes = b"source:a"
    revision: int = 1
    fact: bytes = b"\x01" * 32
    validity: bytes = b"\x02" * 32
    valid_from: int | None = 0
    valid_to: int | None = 10
    tombstoned: bool = False


def word(data, offset, value):
    struct.pack_into("<Q", data, offset, value)


def frame(rows, action, count=None):
    declared = len(rows) if count is None else count
    result = bytearray(HEADER + len(rows) * STRIDE)
    struct.pack_into("<4Q", result, 0, 1, action, declared, STRIDE)
    for index, row in enumerate(rows):
        start = HEADER + index * STRIDE
        word(result, start, len(row.identifier))
        result[start + 8:start + 8 + len(row.identifier)] = row.identifier
        word(result, start + 136, row.revision)
        result[start + 144:start + 176] = row.fact
        result[start + 176:start + 208] = row.validity
        for offset, value in ((208, row.valid_from), (224, row.valid_to)):
            word(result, start + offset, int(value is not None))
            word(result, start + offset + 8, 0 if value is None else value & U64_MAX)
        word(result, start + 240, int(row.tombstoned))
    return bytes(result)


def original_order(row):
    def option(value):
        return (False, 0) if value is None else (True, value)

    return (row.identifier, row.revision, row.fact, row.validity,
            option(row.valid_from), option(row.valid_to), row.tombstoned)


def original_reply(rows, action, count=None):
    declared = len(rows) if count is None else count
    if declared > MAX_ROWS:
        return struct.pack("<8Q", 1, action, declared, 1, U64_MAX, U64_MAX, 0, 0)
    assert declared == len(rows)
    indices = sorted(range(len(rows)), key=lambda index: original_order(rows[index]))
    identities = set()
    status = 0
    error_index = error_rank = U64_MAX
    for rank, index in enumerate(indices):
        row = rows[index]
        if row.fact == bytes(32):
            status = 2
        elif row.validity == bytes(32):
            status = 3
        elif row.valid_from is not None and row.valid_to is not None and row.valid_to <= row.valid_from:
            status = 4
        elif (row.identifier, row.revision) in identities:
            status = 5
        if status:
            error_index, error_rank = index, rank
            break
        identities.add((row.identifier, row.revision))
    retained = len(rows)
    if status == 0 and action == 2:
        live = [index for index in indices if not rows[index].tombstoned]
        dead = [index for index in indices if rows[index].tombstoned]
        indices = live + dead
        retained = len(live)
    header = struct.pack("<8Q", 1, action, declared, status, error_index,
                         error_rank, retained, len(rows))
    return header + b"".join(struct.pack("<Q", index) for index in indices)


class Native:
    def __init__(self, path, symbol):
        self.library = ctypes.CDLL(str(path))
        self.entry = getattr(self.library, symbol)
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.attempted = Counter()
        self.verified = Counter()
        self.maxima = [0, 0, 0]
        self.lock = threading.Lock()

    def call(self, source, workspace_len, expected, group, output_len=None):
        success = isinstance(expected, bytes)
        expected_status = len(expected) if success else expected
        if output_len is None:
            output_len = min(MAX_OUTPUT, len(expected) + 17) if success else 72
        before = (bytes(source), b"\xa5" * output_len, b"\x3c" * workspace_len)
        regions = [bytearray(GUARD + value + GUARD) for value in before]
        arrays = [(ctypes.c_ubyte * len(region)).from_buffer(region) for region in regions]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p)
                    for array in arrays]
        with self.lock:
            self.attempted[group] += 1
            self.maxima = [max(a, len(b)) for a, b in zip(self.maxima, before)]
        status = self.entry(pointers[0], len(source), pointers[1], output_len,
                            pointers[2], workspace_len)
        assert status == expected_status, (group, status, expected_status)
        for region in regions:
            assert region[:len(GUARD)] == GUARD and region[-len(GUARD):] == GUARD
        after = tuple(bytes(region[len(GUARD):-len(GUARD)]) for region in regions)
        assert after[0] == before[0], "native changed the complete source"
        if not success:
            assert status in (INVALID, SHORT)
            assert after == before, "ABI rejection changed output or workspace"
        else:
            assert after[1][:status] == expected, group
            assert after[1][status:] == before[1][status:], "output tail changed"
        with self.lock:
            self.verified[group] += 1

    def rows(self, rows, group, action=None):
        for selected in (1, 2) if action is None else (action,):
            self.call(frame(rows, selected), len(rows) * 16,
                      original_reply(rows, selected), group)


def population():
    base = Row()
    return [
        base,
        base._replace(identifier=b"source:b"),
        base._replace(revision=2),
        base._replace(fact=bytes(32)),
        base._replace(fact=b"\x03" * 32),
        base._replace(validity=bytes(32)),
        base._replace(validity=b"\x04" * 32),
        base._replace(valid_from=None),
        base._replace(valid_to=None),
        base._replace(valid_from=10),
        base._replace(tombstoned=True),
    ]


def semantic_cases(native):
    variants = population()
    assert len(variants) == 11 and len(set(variants)) == 11
    for values in product(variants, repeat=3):
        native.rows(values, "frozen_triples")
    for count in (0, 1, 2, 3, 4, 7, 8, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 257):
        values = [Row(identifier=f"source:{index:05}".encode(), tombstoned=index % 3 == 0)
                  for index in range(count)]
        native.rows(values[::-1], "stable_merge")
    for count in (2, 3, 17, 33):
        native.rows([Row()] * count, "stable_merge")
    rng = random.Random(0x5FF1FE7)
    for _ in range(256):
        values = [rng.choice(variants) for _ in range(rng.randrange(65))]
        native.rows(values, "permutations")
    values = [Row(identifier=identifier, revision=revision)
              for identifier in (b"a", b"a0", b"a" * 127, b"a" * 128, b"b", b"A", b"0", b"-", b":")
              for revision in (1, 2, 256, 1 << 63, U64_MAX)]
    native.rows(values[::-1], "lexical_signed")
    options = (None, -(1 << 63), -1, 0, 1, (1 << 63) - 1)
    values = [Row(valid_from=start, valid_to=end, tombstoned=tombstone)
              for start, end, tombstone in product(options, options, (False, True))]
    native.rows(values[::-1], "lexical_signed")
    values = []
    for offset in range(32):
        digest = bytearray(32)
        digest[offset] = 1
        values.append(Row(fact=bytes(digest)))
        values.append(Row(validity=bytes(digest)))
    native.rows(values[::-1], "lexical_signed")
    invalid_window = Row(valid_from=1, valid_to=0)
    invalid_later = Row(identifier=b"source:z", fact=bytes(32))
    for values in (
        [invalid_window, Row()],
        [invalid_later, Row(), Row()],
        [Row(fact=bytes(32), validity=bytes(32), valid_from=1, valid_to=0), Row()],
        [Row(validity=bytes(32), valid_from=1, valid_to=0), Row()],
        [Row(tombstoned=True, fact=bytes(32)), Row(identifier=b"source:b")],
    ):
        native.rows(values, "error_priority")


def extent_cases(native):
    for count in (4095, 4096, 4097, MAX_ROWS):
        values = [Row(identifier=f"source:{index:05}".encode(), revision=U64_MAX,
                      valid_from=-(1 << 63), valid_to=(1 << 63) - 1,
                      tombstoned=index % 7 == 0) for index in range(count - 1, -1, -1)]
        native.rows(values, "complete_extents")
    assert len(frame(values, 1)) == MAX_SOURCE
    changed = list(values)
    changed[0] = changed[0]._replace(fact=bytes(32))
    native.rows(changed, "complete_extents")
    malformed = bytearray(frame(values, 1))
    word(malformed, HEADER + (MAX_ROWS - 1) * STRIDE + 248, 1)
    native.call(malformed, MAX_WORKSPACE, INVALID, "complete_extents", output_len=63)
    native.call(frame(values, 1) + b"\0", MAX_WORKSPACE, INVALID,
                "complete_extents", output_len=63)
    for count, action in product((MAX_ROWS + 1, U64_MAX), (1, 2)):
        source = frame([], action, count=count)
        expected = original_reply([], action, count=count)
        for capacity in (64, 81):
            native.call(source, 0, expected, "over_limit", output_len=capacity)
        native.call(source, 0, SHORT, "over_limit", output_len=63)
        native.call(source + b"\0", 0, INVALID, "over_limit", output_len=63)
        native.call(source, 1, INVALID, "over_limit", output_len=63)


def rejection_cases(native):
    source = frame([Row(valid_from=None, valid_to=None)], 1)
    expected = original_reply([Row(valid_from=None, valid_to=None)], 1)
    assert len(source) == 320 and len(expected) == 72
    for length in range(len(source)):
        for capacity in (0, 72):
            native.call(source[:length], 16, INVALID, "frame_extents", output_len=capacity)
    for extra in (1, 256):
        for capacity in (0, 72):
            native.call(source + bytes(extra), 16, INVALID, "frame_extents", output_len=capacity)
    for offset, value in (
        (0, 0), (0, 2), (8, 0), (8, 3), (8, U64_MAX),
        (16, 0), (16, 2), (16, MAX_ROWS + 1), (24, 0), (24, 255),
        (32, 1), (40, 1), (48, 1), (56, 1),
    ):
        changed = bytearray(source)
        word(changed, offset, value)
        for capacity in (0, 72):
            native.call(changed, 16, INVALID, "header_shape", output_len=capacity)
    malformed_rows = []
    for offset, value in (
        (0, 0), (0, 129), (0, U64_MAX), (136, 0),
        (208, 2), (208, U64_MAX), (224, 2), (224, U64_MAX),
        (240, 2), (240, U64_MAX), (248, 1),
    ):
        changed = bytearray(source)
        word(changed, HEADER + offset, value)
        malformed_rows.append(changed)
    for value in (0, 32, 47, 0x80, 0xff):
        changed = bytearray(source)
        changed[HEADER + 8] = value
        malformed_rows.append(changed)
    changed = bytearray(source)
    changed[HEADER + 8 + len(Row().identifier)] = 1
    malformed_rows.append(changed)
    for offset in (216, 232):
        changed = bytearray(source)
        word(changed, HEADER + offset, 1)
        malformed_rows.append(changed)
    assert len(malformed_rows) == 19
    for changed in malformed_rows:
        for capacity in (0, 72):
            native.call(changed, 16, INVALID, "row_shape", output_len=capacity)
    for workspace_len, capacity in product((0, 1, 8, 15, 17, 32), (0, 72)):
        native.call(source, workspace_len, INVALID, "workspace_extent", output_len=capacity)
    for capacity in range(72):
        native.call(source, 16, SHORT, "output_capacity", output_len=capacity)
    for capacity in (72, 73, 127):
        native.call(source, 16, expected, "output_capacity", output_len=capacity)
    values = [Row(fact=bytes(32))]
    malformed_semantics = frame(values, 1)
    native.call(malformed_semantics, 16, SHORT, "semantic_after_capacity", output_len=63)
    native.call(malformed_semantics, 16, original_reply(values, 1),
                "semantic_after_capacity", output_len=72)


def concurrent_cases(native):
    variants = population()

    def worker(index):
        values = [variants[index % 11], variants[(index * 3 + 1) % 11],
                  variants[(index * 7 + 2) % 11]]
        native.rows(values, "concurrent")

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(256)))


def identity(path):
    content = path.read_bytes()
    return {"path": str(path), "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--symbol", choices=("f0", "codex_hia_knowledge_support_normalize"), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not sys.flags.optimize
    library = args.library.resolve(strict=True)
    source = args.source.resolve(strict=True)
    report_path = args.report.resolve()
    assert not report_path.exists()
    inputs = [identity(library), identity(source), identity(Path(__file__).resolve(strict=True))]
    report = {
        "schema": "codex.hia.knowledge-support-normalize-raw.v1",
        "passed": False, "symbol": args.symbol, "inputs": inputs,
        "library_sha256": inputs[0]["sha256"], "source_sha256": inputs[1]["sha256"],
        "native_calls": 0, "native_attempts_observed": 0, "checks": [],
        "skipped": 0, "retries": 0, "original_rust_executed": False,
        "whole_consumer_qualified": False, "full_product_migration": False,
    }
    started = time.monotonic()
    native = None
    try:
        native = Native(library, args.symbol)
        semantic_cases(native)
        extent_cases(native)
        rejection_cases(native)
        concurrent_cases(native)
        assert dict(native.attempted) == dict(native.verified) == EXPECTED
        assert native.maxima == [MAX_SOURCE + 1, MAX_OUTPUT, MAX_WORKSPACE]
        report["checks"] = [{"group": group, "native_calls": count, "passed": True}
                            for group, count in sorted(EXPECTED.items())]
        report["passed"] = True
    except BaseException as error:
        report.update(error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    finally:
        if native is not None:
            report.update(native_calls=sum(native.verified.values()),
                          native_attempts_observed=sum(native.attempted.values()),
                          attempted=dict(native.attempted), verified=dict(native.verified),
                          observed_buffer_maxima=native.maxima)
        try:
            report["inputs_unchanged"] = all(identity(Path(row["path"])) == row for row in inputs)
        except BaseException as error:
            report.update(inputs_unchanged=False, input_recheck_error=f"{type(error).__name__}: {error}")
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
