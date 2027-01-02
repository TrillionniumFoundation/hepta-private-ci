#!/usr/bin/env python3
"""Complete canonical projection raw ABI corpus; no Rust qualification claim."""

import argparse
from collections import Counter
import concurrent.futures
import ctypes
from dataclasses import replace
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import resource
import stat
import struct
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
ORACLE_PATH = HERE.parent / "memory_projection_canonicalize_reference.py"
SPEC = importlib.util.spec_from_file_location("canonical_raw_reference", ORACLE_PATH)
assert SPEC is not None and SPEC.loader is not None
ORACLE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = ORACLE
SPEC.loader.exec_module(ORACLE)

EXPECTED = {
    "small_semantic": 37,
    "every_field": 21,
    "orderings": 36,
    "signed_options": 40,
    "complete_extents": 4,
    "concurrent": 32,
    "frame_rejections": 79,
    "row_rejections": 47,
    "capacity_rejections": 69,
    "rejection_order": 2,
}
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
GUARD = 64


def positive_cases():
    for name, nodes, edges in ORACLE.corpus():
        yield "small_semantic", name, nodes, edges
    node_changes = {
        "node_id": "occ:c", "canonical_entity_id": "entity:c",
        "entity_type": "other", "label": "完整\0🙂", "valid_from": -3,
        "valid_to": 9, "memory_id": "memory:other", "memory_revision": 2,
        "source_id": "source:other", "source_revision": -(1 << 63),
    }
    edge_changes = {
        "edge_id": "edge:other", "canonical_relation_id": "arbitrary\0关系",
        "from_node_id": "occ:b", "to_node_id": "occ:a", "relation": "关系\0",
        "valid_from": -3, "valid_to": 9, "memory_id": "memory:other",
        "memory_revision": 2, "source_id": "source:other",
        "source_revision": (1 << 63) - 1,
    }
    for field, value in node_changes.items():
        nodes = [replace(ORACLE.Node(), **{field: value}), ORACLE.node_pair()[1]]
        yield "every_field", "node_" + field, nodes, [ORACLE.Edge()]
    for field, value in edge_changes.items():
        yield "every_field", "edge_" + field, ORACLE.node_pair(), [replace(ORACLE.Edge(), **{field: value})]
    nodes = [*ORACLE.node_pair(), ORACLE.Node(node_id="occ:c")]
    edges = [ORACLE.Edge(edge_id="edge:c"), ORACLE.Edge(edge_id="edge:a"), ORACLE.Edge(edge_id="edge:b")]
    for ni, ns in enumerate(itertools.permutations(nodes)):
        for ei, es in enumerate(itertools.permutations(edges)):
            yield "orderings", f"order_{ni}_{ei}", list(ns), list(es)
    extremes = [-(1 << 63), -1, 0, (1 << 63) - 1]
    for i, start in enumerate(extremes):
        for j, end in enumerate([None, *extremes]):
            yield "signed_options", f"node_{i}_{j}", [replace(ORACLE.Node(), valid_from=start, valid_to=end), ORACLE.node_pair()[1]], [ORACLE.Edge()]
            yield "signed_options", f"edge_{i}_{j}", ORACLE.node_pair(), [ORACLE.Edge(valid_from=start, valid_to=end)]
    yield "complete_extents", "node_text_beyond_1mib", [replace(ORACLE.Node(), label="x" * (1_048_576 + 17) + "尾"), ORACLE.node_pair()[1]], [ORACLE.Edge()]
    yield "complete_extents", "edge_text_beyond_1mib", ORACLE.node_pair(), [ORACLE.Edge(relation="x" * (1_048_576 + 19) + "尾")]
    nodes = [ORACLE.Node(node_id=f"occ:{i}", canonical_entity_id=f"entity:{i}") for i in range(10_000)]
    edges = [ORACLE.Edge(edge_id=f"edge:{i}", from_node_id=f"occ:{i % 10_000}", to_node_id=f"occ:{(i + 1) % 10_000}", relation=f"relation:{i % 5}") for i in range(50_000)]
    yield "complete_extents", "complete_10000_nodes_50000_edges", nodes, edges
    del nodes, edges
    nodes = [ORACLE.Node(node_id=f"occ:{i}", canonical_entity_id=f"entity:{i % 2}") for i in range(65_537)]
    yield "complete_extents", "pure_function_65537_occurrences", nodes, []


def census():
    return {
        "schema": "codex.hia.memory-projection-canonicalize.corpus.v1",
        "native_executed": False,
        "planned_native_calls": dict(EXPECTED),
        "planned_native_call_total": sum(EXPECTED.values()),
        "complete_owner_population": {"nodes": 10_000, "edges": 50_000},
        "pure_function_occurrences": 65_537,
        "payload_tail_bytes_compared": True,
        "original_rust_executed": False,
    }


def file_identity(path):
    before = path.stat(follow_symlinks=False)
    assert stat.S_ISREG(before.st_mode)
    raw = path.read_bytes()
    after = path.stat(follow_symlinks=False)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")
    assert tuple(getattr(before, key) for key in fields) == tuple(getattr(after, key) for key in fields)
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "physical": {key: getattr(after, key) for key in fields}}


class Calls:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.attempted = Counter()
        self.verified = Counter()
        self.lock = threading.Lock()
        self.maxima = [0, 0, 0]
        self.records = []

    @staticmethod
    def buffer(content, fill):
        size = len(content)
        value = (ctypes.c_ubyte * (size + GUARD * 2))()
        ctypes.memset(value, fill, size + GUARD * 2)
        if size:
            ctypes.memmove(ctypes.addressof(value) + GUARD, content, size)
        return value

    def invoke(self, group, name, source, output_size, workspace_size, expected=None, status=64):
        initial_output = bytes([0xA5]) * output_size
        initial_work = bytes([0x5A]) * workspace_size
        buffers = [self.buffer(source, 0xD3), self.buffer(initial_output, 0xA5), self.buffer(initial_work, 0x5A)]
        sizes = [len(source), output_size, workspace_size]
        with self.lock:
            self.attempted[group] += 1
            self.maxima = [max(old, new) for old, new in zip(self.maxima, sizes)]
        started = time.monotonic()
        result = self.function(*itertools.chain.from_iterable((ctypes.addressof(value) + GUARD, size) for value, size in zip(buffers, sizes)))
        assert result == status, (group, name, result, status)
        outputs = []
        for buffer, size, fill in zip(buffers, sizes, (0xD3, 0xA5, 0x5A)):
            assert bytes(buffer[:GUARD]) == bytes([fill]) * GUARD, (name, "prefix canary")
            assert bytes(buffer[GUARD + size:]) == bytes([fill]) * GUARD, (name, "suffix canary")
            outputs.append(bytes(buffer[GUARD:GUARD + size]))
        assert outputs[0] == source, (name, "source mutation")
        if result != 64:
            assert outputs[1:] == [initial_output, initial_work], (name, "rejection mutation")
        else:
            assert expected is not None
            ORACLE.assert_successful_buffers(expected, outputs[1], outputs[2])
            assert outputs[1][64:] == initial_output[64:]
            required = 640 + 184 * (expected["header"][4] + expected["header"][5])
            assert outputs[2][required:] == initial_work[required:]
        row = {"group": group, "case": name, "returned": result, "source_bytes": len(source),
               "source_sha256": hashlib.sha256(source).hexdigest(),
               "output_sha256": hashlib.sha256(outputs[1]).hexdigest(),
               "workspace_sha256": hashlib.sha256(outputs[2]).hexdigest(),
               "elapsed_seconds": time.monotonic() - started}
        with self.lock:
            self.verified[group] += 1
            self.records.append(row)

    def semantic(self, group, name, nodes, edges):
        source = ORACLE.source_bytes(nodes, edges)
        expected = ORACLE.reference(nodes, edges)
        self.invoke(group, name, source, 80, ORACLE.workspace_size(nodes, edges) + 17, expected)


def rejections(calls):
    nodes, edges = ORACLE.node_pair(), [ORACLE.Edge()]
    valid = ORACLE.source_bytes(nodes, edges)
    capacity = ORACLE.workspace_size(nodes, edges)
    for size in range(64):
        calls.invoke("frame_rejections", f"header_prefix_{size}", valid[:size], 64, capacity, status=INVALID)
    mutations = ((0, 2), (8, (1 << 64) - 1), (16, (1 << 64) - 1), (24, 0), (32, 0),
                 (40, 0), (48, len(valid) - 1), (56, 1), (64, 0), (72, (1 << 64) - 1),
                 (64 + 104, 2), (64 + 112, 1), (64 + 136, 1))
    for i, (offset, value) in enumerate(mutations):
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, offset, value)
        calls.invoke("frame_rejections", f"mutated_word_{i}", bytes(raw), 64, capacity, status=INVALID)
    for name, raw in (("truncated", valid[:-1]), ("trailing", valid + b"x")):
        calls.invoke("frame_rejections", name, raw, 64, capacity, status=INVALID)
    for size in range(64):
        calls.invoke("capacity_rejections", f"output_{size}", valid, size, capacity, status=SHORT)
    for size in (0, 1, 639, 640, capacity - 1):
        calls.invoke("capacity_rejections", f"workspace_{size}", valid, 64, size, status=SHORT)
    for row_index, (offset, text_count, number_offset) in enumerate(((64, 6, 96), (208, 6, 96), (352, 7, 112))):
        for field in range(text_count):
            for word in (0, 8):
                raw = bytearray(valid)
                struct.pack_into("<Q", raw, offset + 16 * field + word, (1 << 64) - 1)
                calls.invoke("row_rejections", f"descriptor_{row_index}_{field}_{word}", bytes(raw), 64, capacity, status=INVALID)
        for relative, value in ((number_offset + 8, 2), (number_offset + 16, 1), (number_offset + 40, 1)):
            raw = bytearray(valid)
            struct.pack_into("<Q", raw, offset + relative, value)
            calls.invoke("row_rejections", f"numeric_shape_{row_index}_{relative}", bytes(raw), 64, capacity, status=INVALID)
    calls.invoke("rejection_order", "invalid_before_short", b"", 0, 0, status=INVALID)
    semantic_bad = ORACLE.source_bytes([ORACLE.Node(canonical_entity_id="")], [])
    calls.invoke("rejection_order", "short_before_semantic", semantic_bad, 63, 0, status=SHORT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--symbol", choices=("f0", "codex_hia_memory_projection_canonicalize"), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not sys.flags.optimize
    resource.setrlimit(resource.RLIMIT_CPU, (55, 55))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    paths = [args.library.resolve(strict=True), args.source.resolve(strict=True), Path(__file__).resolve(), ORACLE_PATH]
    original_inputs = [file_identity(path) for path in paths]
    report = {"schema": "codex.hia.memory-projection-canonicalize-raw.v1", "passed": False,
              "symbol": args.symbol, "inputs": original_inputs, "corpus": census(), "skipped": 0,
              "retries": 0, "original_rust_executed": False, "whole_consumer_qualified": False,
              "full_product_migration": False, "native_calls": 0, "native_attempts_observed": 0}
    started = time.monotonic()
    calls = None
    try:
        calls = Calls(paths[0], args.symbol)
        for group, name, nodes, edges in positive_cases():
            calls.semantic(group, name, nodes, edges)
        rejections(calls)

        def run_concurrent(worker):
            for iteration in range(8):
                nodes = [replace(ORACLE.Node(), label=f"worker-{worker}-{iteration}"), ORACLE.node_pair()[1]]
                calls.semantic("concurrent", f"concurrent_{worker}_{iteration}", nodes, [ORACLE.Edge()])

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for future in [pool.submit(run_concurrent, worker) for worker in range(4)]:
                future.result()
        assert dict(calls.attempted) == EXPECTED, dict(calls.attempted)
        assert dict(calls.verified) == EXPECTED, dict(calls.verified)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        if calls is not None:
            report.update(attempted=dict(calls.attempted), verified=dict(calls.verified),
                          native_calls=sum(calls.verified.values()), native_attempts_observed=sum(calls.attempted.values()),
                          observed_buffer_maxima=calls.maxima, checks=calls.records)
        try:
            report["inputs_unchanged"] = original_inputs == [file_identity(path) for path in paths]
        except BaseException as error:
            report.update(inputs_unchanged=False, input_recheck_error=f"{type(error).__name__}: {error}")
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - started
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({key: report[key] for key in ("passed", "native_calls", "elapsed_seconds")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
