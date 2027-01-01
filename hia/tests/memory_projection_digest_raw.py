#!/usr/bin/env python3
"""Complete raw ABI differential for the Memory projection digest continuation."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import sys
import threading
import time
import traceback
from typing import NamedTuple

HEADER = 64
REPLY = 160
WORKSPACE = 608
CAPACITY = 1_048_576
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
U64_MAX = (1 << 64) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
GUARD = b"\xb7" * 31
DOMAINS = (
    b"hepta:cognitive:kg-projection-input:v1",
    b"hepta:cognitive:kg-projection-output:v1",
)
HEAD_FIELDS = ("text", "number", "text", "text", "text", "text")
NODE_FIELDS = (
    "text", "text", "text", "text", "number", "optional",
    "text", "number", "text", "number",
)
EDGE_FIELDS = (
    "text", "text", "text", "text", "text", "number",
    "optional", "text", "number", "text", "number",
)


class Case(NamedTuple):
    domain: int
    scope: bytes
    first: tuple
    second: tuple = ()


def head(index):
    text = f"head:{index}".encode()
    return (text, index, text + b":digest", b"verified", b"live", text + b":facts")


def node(index):
    text = f"node:{index}".encode()
    return (
        text, text + b":canonical", b"type", text + b":label", index,
        None if index % 2 else I64_MIN, text + b":memory", -index,
        text + b":source", I64_MAX - abs(index),
    )


def edge(index):
    text = f"edge:{index}".encode()
    return (
        text, text + b":canonical", text + b":from", text + b":to",
        text + b":relation", -index, None if index % 2 else I64_MAX,
        text + b":memory", index, text + b":source", I64_MIN + abs(index),
    )


def altered(values, index, replacement):
    result = list(values)
    result[index] = replacement
    return tuple(result)


def field_bytes(kind, value):
    if kind == "text":
        return struct.pack("<Q", len(value)) + value
    if kind == "number":
        return struct.pack("<q", value)
    if kind == "optional":
        return b"\0" if value is None else b"\1" + struct.pack("<q", value)
    raise AssertionError(kind)


def fields(case):
    yield (0, 0, 0, "text", case.scope)
    yield ("count", len(case.first))
    schema = HEAD_FIELDS if case.domain == 1 else NODE_FIELDS
    for row, values in enumerate(case.first):
        assert len(values) == len(schema)
        for index, (kind, value) in enumerate(zip(schema, values, strict=True)):
            yield (case.domain, row, index, kind, value)
    if case.domain == 2:
        yield ("count", len(case.second))
        for row, values in enumerate(case.second):
            assert len(values) == len(EDGE_FIELDS)
            for index, (kind, value) in enumerate(zip(EDGE_FIELDS, values, strict=True)):
                yield (3, row, index, kind, value)


def canonical_parts(case):
    yield DOMAINS[case.domain - 1]
    yield case.scope
    yield struct.pack(">Q", len(case.first))
    schema = HEAD_FIELDS if case.domain == 1 else NODE_FIELDS
    for values in case.first:
        for kind, value in zip(schema, values, strict=True):
            yield value if kind == "text" else struct.pack(">q", I64_MIN if value is None else value)
    if case.domain == 2:
        yield struct.pack(">Q", len(case.second))
        for values in case.second:
            for kind, value in zip(EDGE_FIELDS, values, strict=True):
                yield value if kind == "text" else struct.pack(">q", I64_MIN if value is None else value)


def original_digest(case):
    digest = hashlib.sha256()
    canonical_bytes = 0
    for part in canonical_parts(case):
        digest.update(struct.pack(">Q", len(part)))
        digest.update(part)
        canonical_bytes += 8 + len(part)
    return digest.digest(), canonical_bytes


def chunks(case, capacity):
    pending = bytearray()
    for item in fields(case):
        if item[0] == "count":
            continue
        value = field_bytes(item[3], item[4])
        position = 0
        while position < len(value):
            take = min(capacity - len(pending), len(value) - position)
            pending.extend(value[position:position + take])
            position += take
            if len(pending) == capacity:
                yield bytes(pending)
                pending.clear()
    if pending:
        yield bytes(pending)


def typed_size(case):
    return sum(len(field_bytes(item[3], item[4]))
               for item in fields(case) if item[0] != "count")


class Cursor:
    """Independent field-position oracle over the complete original values."""

    def __init__(self, case):
        self.items = iter(fields(case))
        self.total = 8 + len(DOMAINS[case.domain - 1])
        self.current = None
        self.raw = b""
        self.position = 0
        self.advance()

    def advance(self):
        self.position = 0
        for item in self.items:
            if item[0] == "count":
                self.total += 16
                continue
            self.current = item
            self.raw = field_bytes(item[3], item[4])
            return
        self.current = None
        self.raw = b""

    def consume(self, size):
        while size:
            assert self.current is not None
            before = self.position
            take = min(size, len(self.raw) - before)
            self.position += take
            size -= take
            if self.current[3] == "text":
                self.total += 8 if before < 8 <= self.position else 0
                self.total += max(0, self.position - 8) - max(0, before - 8)
            elif self.position == len(self.raw):
                self.total += 16
            if self.position == len(self.raw):
                self.advance()

    def words(self):
        if self.current is None:
            return (4, 0, 0, 0, 0, 0, 0)
        phase, row, field, kind, _ = self.current
        if kind == "text" and self.position >= 8:
            return (phase, row, field, 1, len(self.raw) - self.position, 0, 0)
        if kind == "optional" and self.position == 0:
            return (phase, row, field, 2, 0, 0, 0)
        partial = self.raw[:self.position]
        if kind == "optional":
            assert partial[:1] == b"\1"
            partial = partial[1:]
        return (phase, row, field, 0, 0, len(partial), int.from_bytes(partial, "little"))


def request(action, domain, sequence, first, second, typed, payload=b""):
    return struct.pack("<8Q", 1, action, domain, sequence, first, second, len(payload), typed) + payload


def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]


def put(data, offset, value):
    struct.pack_into("<Q", data, offset, value)


class Native:
    def __init__(self, path, symbol):
        self.library = ctypes.CDLL(str(path))
        self.entry = getattr(self.library, symbol)
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.attempted = Counter()
        self.verified = Counter()
        self.cases = Counter()
        self.maxima = [0, 0, 0]
        self.lock = threading.Lock()

    def verify(self, group):
        with self.lock:
            self.verified[group] += 1

    def case_done(self, group):
        with self.lock:
            self.cases[group] += 1

    def call(self, source, workspace, expected, group, output_size=REPLY + 17):
        before = (bytes(source), b"\xa5" * output_size, bytes(workspace))
        regions = [bytearray(GUARD + value + GUARD) for value in before]
        arrays = [(ctypes.c_ubyte * len(region)).from_buffer(region) for region in regions]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p)
                    for array in arrays]
        with self.lock:
            self.attempted[group] += 1
            self.maxima = [max(a, len(b)) for a, b in zip(self.maxima, before, strict=True)]
        status = self.entry(pointers[0], len(source), pointers[1], output_size,
                            pointers[2], len(workspace))
        assert status == expected, (group, status, expected)
        for region in regions:
            assert region[:len(GUARD)] == GUARD and region[-len(GUARD):] == GUARD
        after = tuple(bytes(region[len(GUARD):-len(GUARD)]) for region in regions)
        assert after[0] == before[0]
        if expected in (INVALID, SHORT):
            assert after == before, group
            self.verify(group)
        else:
            assert expected == REPLY
            assert after[1][REPLY:] == before[1][REPLY:]
            assert after[2][WORKSPACE:] == before[2][WORKSPACE:]
        return after[1][:REPLY], after[2]


class Session:
    def __init__(self, native, case, group):
        self.native = native
        self.case = case
        self.group = group
        self.sequence = 0
        self.typed = 0
        self.cursor = Cursor(case)
        self.workspace = bytes(WORKSPACE) + b"\x3c" * 17
        self.digest, self.total = original_digest(case)
        self.exchange(1)

    def exchange(self, action, payload=b""):
        source = request(action, self.case.domain, self.sequence,
                         len(self.case.first), len(self.case.second), self.typed, payload)
        output, workspace = self.native.call(source, self.workspace, REPLY, self.group)
        if action == 2:
            self.cursor.consume(len(payload))
        self.sequence += 1
        self.typed += len(payload)
        phase, row, field, stage, remaining, have, accum = self.cursor.words()
        life = 2 if action == 3 else 1
        expected = bytearray(REPLY)
        expected_words = {
            0: 1, 8: action, 16: self.sequence, 24: self.case.domain,
            32: self.typed, 40: self.cursor.total, 48: phase, 56: row,
            64: field, 72: stage, 80: remaining, 88: have,
            96: len(self.case.first), 104: len(self.case.second), 144: life, 152: 0,
        }
        for offset, value in expected_words.items():
            put(expected, offset, value)
        if action == 3:
            assert self.cursor.current is None and self.cursor.total == self.total
            expected[112:144] = self.digest
        assert output == expected, (self.group, action, output.hex(), expected.hex())
        workspace_words = {
            0: 1, 8: life, 16: self.cursor.total,
            24: 0 if action == 3 else self.cursor.total & 63,
            32: self.case.domain, 40: self.sequence, 48: self.typed, 56: 0,
            128: phase, 136: row, 144: field, 152: stage, 160: remaining,
            168: accum, 176: have, 184: len(self.case.first), 192: len(self.case.second),
        }
        assert all(word(workspace, offset) == value for offset, value in workspace_words.items())
        assert workspace[200:320] == bytes(120)
        if action == 3:
            assert b"".join(struct.pack(">Q", word(workspace, n))
                            for n in range(320, 352, 8)) == self.digest
        self.workspace = workspace
        self.native.verify(self.group)
        return source

    def run(self, chunk_size):
        for payload in chunks(self.case, chunk_size):
            self.exchange(2, payload)
        self.exchange(3)
        self.native.case_done(self.group)


def semantic_cases():
    for domain in (1, 2):
        yield "empty", Case(domain, b"", ()), 64
    for value in (I64_MIN, -1, 0, 1, I64_MAX):
        h = altered(head(0), 1, value)
        n = altered(altered(altered(node(0), 4, value), 7, value), 9, value)
        e = altered(altered(altered(edge(0), 5, value), 8, value), 10, value)
        for option in (None, I64_MIN, -1, 0, 1, I64_MAX):
            yield "signed_optional", Case(1, "scope:\0中".encode(), (h, h)), 31
            yield "signed_optional", Case(2, b"scope", (altered(n, 5, option),),
                                           (altered(e, 6, option),)), 31
    for domain, base, schema in ((1, head(7), HEAD_FIELDS), (2, node(7), NODE_FIELDS),
                                 (3, edge(7), EDGE_FIELDS)):
        for index, kind in enumerate(schema):
            if kind == "text":
                value = b"\0\xcf\x80:new"
            elif kind == "optional":
                value = I64_MIN if base[index] is None else None
            else:
                value = I64_MAX if base[index] == -7 else -7
            assert value != base[index]
            changed = altered(base, index, value)
            case = (Case(1, b"scope", (changed,)) if domain == 1 else
                    Case(2, b"scope", (changed,), (edge(7),)) if domain == 2 else
                    Case(2, b"scope", (node(7),), (changed,)))
            yield "each_field", case, 64
    for count in (0, 1, 2, 7, 31):
        hs = tuple(head(i) for i in range(count))
        ns = tuple(node(i) for i in range(count))
        es = tuple(edge(i) for i in range(count))
        for reverse in (False, True):
            yield "population_order", Case(1, b"scope", hs[::-1] if reverse else hs), 257
            yield "population_order", Case(2, b"scope", ns[::-1] if reverse else ns,
                                             es[::-1] if reverse else es), 257
        yield "population_order", Case(1, b"scope", hs + hs), 257
        yield "population_order", Case(2, b"scope", ns + ns, es + es), 257
    for size in (0, 1, 7, 8, 9, 31, 55, 56, 63, 64, 65, 127, 128, 129, 255, 256):
        scope = b"x" * size if size < 3 else b"\xcf\x80\0" + b"x" * (size - 3)
        for capacity in (1, 7, 8, 31, 64, 257, 65_536):
            for domain in (1, 2):
                yield "chunk_boundaries", Case(domain, scope, ()), capacity
    for capacity in (1, 7, 8, 9, 31, 64, 65):
        yield "typed_boundaries", Case(1, b"scope", (head(-1), head(1))), capacity
        yield "typed_boundaries", Case(2, b"scope", (node(-1), node(1)),
                                      (edge(-1), edge(1))), capacity
    large = bytearray(b"x" * (CAPACITY + 257))
    for index in (0, 65_535, 65_536, CAPACITY - 1, CAPACITY, len(large) - 1):
        large[index] = 0 if large[index] else 120
        content = bytes(large)
        yield "beyond_generic_extent", Case(1, content, (altered(head(1), 5, content),)), 65_536
        yield "beyond_generic_extent", Case(2, content,
                                           (altered(node(1), 3, content),),
                                           (altered(edge(1), 4, content),)), 65_536
        large[index] = 120
    yield "complete_population", Case(1, b"scope", tuple(head(i) for i in range(10_000))), 65_536
    yield "complete_population", Case(2, b"scope", tuple(node(i) for i in range(10_000)),
                                      tuple(edge(i) for i in range(50_000))), 65_536


STATE_MUTATIONS = (
    (0, 2), (8, 2), (16, 1 << 61), (24, 64), (32, 3),
    (40, 0), (40, U64_MAX), (48, 1 << 61), (56, 1),
    (128, 5), (136, 1), (144, 6), (152, 3), (160, U64_MAX),
    (168, 1), (176, 8), (184, 1), (192, 1), (200, 1), (312, 1),
)
NEGATIVE_CALLS = {
    "negative_header": 148,
    "negative_capacity": 166,
    "negative_state": 48,
    "negative_tape": 5,
    "negative_finish": 1,
    "negative_replay": 4,
    "rejection_setup": 5,
}
SUCCESS_CASES = {
    "empty": 2,
    "signed_optional": 60,
    "each_field": 27,
    "population_order": 30,
    "chunk_boundaries": 224,
    "typed_boundaries": 14,
    "beyond_generic_extent": 12,
    "complete_population": 2,
    "concurrent": 32,
}


def rejection_cases(native):
    fresh = bytes(WORKSPACE) + b"\x3c" * 17
    begin = request(1, 1, 0, 0, 0, 0)
    for size in range(HEADER):
        for capacity in (0, REPLY):
            native.call(begin[:size], fresh, INVALID, "negative_header", capacity)
    for capacity in (0, REPLY):
        native.call(begin + b"\0", fresh, INVALID, "negative_header", capacity)
    for offset, value in (
        (0, 0), (0, 2), (8, 0), (8, 4), (8, U64_MAX),
        (16, 0), (16, 3), (40, 1), (48, 1),
    ):
        source = bytearray(begin)
        put(source, offset, value)
        for capacity in (0, REPLY):
            native.call(source, fresh, INVALID, "negative_header", capacity)
    for capacity in range(REPLY):
        native.call(begin, fresh, SHORT, "negative_capacity", capacity)
    for capacity in (0, 1, WORKSPACE - 1):
        native.call(begin, bytes(capacity), SHORT, "negative_capacity")
    native.call(request(2, 1, 1, 0, 0, 0, bytes(CAPACITY + 1 - HEADER)),
                fresh, INVALID, "negative_capacity")
    native.call(begin, fresh, INVALID, "negative_capacity", CAPACITY + 1)
    native.call(begin, bytes(CAPACITY + 1), INVALID, "negative_capacity")

    empty = Session(native, Case(1, b"", ()), "rejection_setup")
    payload = bytes(8)
    continuation = request(2, 1, empty.sequence, 0, 0, 0, payload)
    for offset, value in STATE_MUTATIONS:
        changed = bytearray(empty.workspace)
        put(changed, offset, value)
        native.call(continuation, changed, INVALID, "negative_state")
        native.call(continuation, changed, SHORT, "negative_state", REPLY - 1)
    for offset, value in ((16, 2), (24, 0), (24, 2), (32, 1), (40, 1), (56, 1)):
        source = bytearray(continuation)
        put(source, offset, value)
        native.call(source, empty.workspace, INVALID, "negative_state")
    for offset in (24, 56):
        source = bytearray(begin)
        put(source, offset, 1)
        native.call(source, fresh, INVALID, "negative_state")
    native.call(begin, empty.workspace, INVALID, "negative_replay")

    output_case = Case(2, b"", (node(1),))
    output = Session(native, output_case, "rejection_setup")
    prefix = bytes(5 * 8) + struct.pack("<q", I64_MIN)
    for tag in (2, 255):
        source = request(2, 2, output.sequence, 1, 0, 0, prefix + bytes([tag]))
        native.call(source, output.workspace, INVALID, "negative_tape")
    native.call(request(2, 1, empty.sequence, 0, 0, 0, struct.pack("<Q", U64_MAX)),
                empty.workspace, INVALID, "negative_tape")
    complete = b"".join(chunks(output_case, CAPACITY - HEADER))
    native.call(request(2, 2, output.sequence, 1, 0, 0, complete + b"\0"),
                output.workspace, INVALID, "negative_tape")
    native.call(request(2, 1, empty.sequence, 0, 0, 0),
                empty.workspace, INVALID, "negative_tape")

    first = empty.exchange(2, bytes(3))
    native.call(first, empty.workspace, INVALID, "negative_replay")
    native.call(request(3, 1, empty.sequence, 0, 0, empty.typed),
                empty.workspace, INVALID, "negative_finish")
    empty.exchange(2, bytes(5))
    finish = empty.exchange(3)
    native.call(finish, empty.workspace, INVALID, "negative_replay")
    native.call(request(2, 1, empty.sequence, 0, 0, empty.typed, b"\0"),
                empty.workspace, INVALID, "negative_replay")


def concurrent_cases(native):
    def worker(index):
        case = (Case(1, f"scope:{index}".encode(), (head(index), head(-index)))
                if index % 2 == 0 else
                Case(2, f"scope:{index}".encode(), (node(index),), (edge(-index),)))
        Session(native, case, "concurrent").run(31)
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(32)))


def census():
    cases = Counter()
    calls = Counter()
    extents = []
    for group, case, capacity in semantic_cases():
        extent = typed_size(case)
        calls[group] += 2 + (extent + capacity - 1) // capacity
        cases[group] += 1
        if group in ("beyond_generic_extent", "complete_population"):
            extents.append({"group": group, "domain": case.domain,
                            "first_rows": len(case.first), "second_rows": len(case.second),
                            "typed_bytes": extent, "chunk_bytes": capacity})
    for index in range(32):
        case = (Case(1, f"scope:{index}".encode(), (head(index), head(-index)))
                if index % 2 == 0 else
                Case(2, f"scope:{index}".encode(), (node(index),), (edge(-index),)))
        calls["concurrent"] += 2 + (typed_size(case) + 30) // 31
        cases["concurrent"] += 1
    assert dict(cases) == SUCCESS_CASES
    calls.update(NEGATIVE_CALLS)
    return {
        "schema": "codex.hia.memory-projection-digest.corpus.v1",
        "native_executed": False,
        "success_cases": dict(sorted(cases.items())),
        "planned_native_calls": dict(sorted(calls.items())),
        "planned_native_call_total": sum(calls.values()),
        "complete_extents": extents,
    }


def identity(path):
    content = path.read_bytes()
    return {"path": str(path), "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path)
    parser.add_argument("--symbol", choices=("f0", "codex_hia_memory_projection_digest"))
    parser.add_argument("--source", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--census", action="store_true")
    args = parser.parse_args()
    assert not sys.flags.optimize
    report_path = args.report.resolve()
    assert not report_path.exists()
    if args.census:
        assert args.library is None and args.symbol is None and args.source is None
        plan = census()
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps(plan, sort_keys=True))
        return 0
    assert args.library is not None and args.symbol is not None and args.source is not None
    library = args.library.resolve(strict=True)
    source = args.source.resolve(strict=True)
    inputs = [identity(library), identity(source), identity(Path(__file__).resolve(strict=True))]
    report = {
        "schema": "codex.hia.memory-projection-digest-raw.v1",
        "passed": False, "symbol": args.symbol, "inputs": inputs,
        "library_sha256": inputs[0]["sha256"], "source_sha256": inputs[1]["sha256"],
        "native_calls": 0, "native_attempts_observed": 0, "checks": [],
        "skipped": 0, "retries": 0, "original_rust_executed": False,
        "whole_consumer_qualified": False, "full_product_migration": False,
    }
    started = time.monotonic()
    native = None
    try:
        plan = census()
        report["corpus"] = plan
        native = Native(library, args.symbol)
        for group, case, capacity in semantic_cases():
            Session(native, case, group).run(capacity)
        rejection_cases(native)
        concurrent_cases(native)
        expected = plan["planned_native_calls"]
        assert dict(native.attempted) == dict(native.verified) == expected
        assert dict(native.cases) == SUCCESS_CASES
        assert native.maxima == [CAPACITY + 1, CAPACITY + 1, CAPACITY + 1]
        report["checks"] = [{"group": group, "native_calls": count, "passed": True}
                            for group, count in sorted(expected.items())]
        report["passed"] = True
    except BaseException as error:
        report.update(error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    finally:
        if native is not None:
            report.update(native_calls=sum(native.verified.values()),
                          native_attempts_observed=sum(native.attempted.values()),
                          attempted=dict(native.attempted), verified=dict(native.verified),
                          success_cases=dict(native.cases), observed_buffer_maxima=native.maxima)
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
