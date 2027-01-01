#!/usr/bin/env python3
"""Actual private-memo ABI controls; independent of original stateless gates."""

import argparse
from collections import Counter
import concurrent.futures
import ctypes
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import struct
import sys
import threading
import time

GRAPH = int.from_bytes(b"HKGCAC01", "little")
CONTROL = int.from_bytes(b"HKGMAN01", "little")
STATE = int.from_bytes(b"HKGMEM01", "little")
INVALID = 0xFFFFFFFF
BASE = 16 * 1024 * 1024
MAX_KEY = 16 * 1024
MAX_ENTRIES = 128 * 1024
MAX_RETAINED = 48 * 1024 * 1024
BUCKET_START = 128 + MAX_KEY
DESCRIPTOR_START = BUCKET_START + 65536 * 8
RECORDS = []
ATTEMPTS = 0
CONTEXT_COUNT = 0
EXPECTED = {
    "original_cold": 138, "original_warm": 138,
    "bounded_graph": 24, "key_extent_graph": 10, "concurrent_graph": 32,
    "initialize": 7, "destroy": 7, "destroy_twice_rejection": 7,
    "header_rejection": 12, "active_initialize_rejection": 1,
    "unknown_action_rejection": 1,
}


def case_group(name):
    for prefix, group in (("cold_", "original_cold"), ("warm_", "original_warm"),
                          ("bounded_", "bounded_graph"), ("key_extent_", "key_extent_graph"),
                          ("concurrent_", "concurrent_graph"), ("reject_header_", "header_rejection")):
        if name.startswith(prefix):
            return group
    return {"initialize": "initialize", "destroy": "destroy",
            "destroy_twice_rejected": "destroy_twice_rejection",
            "initialize_active_rejected": "active_initialize_rejection",
            "unknown_action_rejected": "unknown_action_rejection"}[name]
LOCK = threading.Lock()


def word(data, at):
    return struct.unpack_from("<Q", data, at)[0]


def bucket(key):
    value = 0x9E3779B97F4A7C15
    index = 0
    while index < len(key):
        width = 8 if len(key) - index >= 8 else 1
        item = int.from_bytes(key[index:index + width], "little")
        value = (((value << 7) | (value >> 57)) & ((1 << 64) - 1)) ^ item
        index += width
    for multiplier in (0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53):
        value ^= value >> 33
        value = value * multiplier & ((1 << 64) - 1)
    value ^= value >> 33
    return value & 65535


class Context:
    def __init__(self, function, oracle, base=BASE, entries=MAX_ENTRIES, budget=MAX_RETAINED):
        global CONTEXT_COUNT
        self.identifier = CONTEXT_COUNT
        CONTEXT_COUNT += 1
        self.function, self.oracle = function, oracle
        self.base, self.entries, self.budget = base, entries, budget
        self.extent = base + DESCRIPTOR_START + entries * 56 + budget
        self.buffer = (ctypes.c_ubyte * (self.extent + 128))()
        self.address = ctypes.addressof(self.buffer) + 64
        ctypes.memset(self.address - 64, 0x5A, 64)
        ctypes.memset(self.address + self.extent, 0x5A, 64)
        self.lock = threading.Lock()
        self.control("initialize", 1, entries, budget)

    def read(self, start, count):
        return ctypes.string_at(self.address + start, count)

    def put(self, offset, value):
        ctypes.memmove(self.address + offset, struct.pack("<Q", value), 8)

    def invoke(self, name, source, expected=64, output_size=64, unchanged=False):
        before = hashlib.sha256(self.read(0, self.extent)).hexdigest() if unchanged else None
        src = ctypes.create_string_buffer(bytes([0xD3]) * 64 + source + bytes([0xD3]) * 64)
        out = (ctypes.c_ubyte * (output_size + 128))()
        ctypes.memset(ctypes.addressof(out), 0xA5, len(out))
        global ATTEMPTS
        with LOCK:
            ATTEMPTS += 1
        started = time.monotonic()
        status = self.function(ctypes.addressof(src) + 64, len(source),
                               ctypes.addressof(out) + 64, output_size,
                               self.address, self.extent)
        assert status == expected, (name, status, expected)
        assert src.raw[:64] == bytes([0xD3]) * 64
        assert src.raw[64:64 + len(source)] == source
        assert src.raw[64 + len(source):64 + len(source) + 64] == bytes([0xD3]) * 64
        assert bytes(out[:64]) == bytes([0xA5]) * 64
        assert bytes(out[64 + output_size:]) == bytes([0xA5]) * 64
        assert bytes(self.buffer[:64]) == bytes([0x5A]) * 64
        assert bytes(self.buffer[64 + self.extent:]) == bytes([0x5A]) * 64
        output = bytes(out[64:64 + output_size])
        if unchanged:
            assert hashlib.sha256(self.read(0, self.extent)).hexdigest() == before
            assert output == bytes([0xA5]) * output_size
        with LOCK:
            RECORDS.append({"name": name, "context": self.identifier, "group": case_group(name), "returned": status, "source_bytes": len(source),
                            "source_sha256": hashlib.sha256(source).hexdigest(),
                            "output_sha256": hashlib.sha256(output).hexdigest(),
                            "workspace_bytes": self.extent, "unchanged_on_rejection": unchanged,
                            "elapsed_seconds": time.monotonic() - started})
        return output

    def control(self, name, action, entries=0, budget=0, expected=64):
        source = struct.pack("<8Q", CONTROL, action, self.base, entries, budget, 0, 0, 0)
        output = self.invoke(name, source, expected, unchanged=expected != 64)
        if expected == 64:
            assert struct.unpack_from("<3Q", output) == (1, action, self.base)
        return output

    def graph(self, name, nodes, edges):
        source = bytearray(self.oracle.source_bytes(nodes, edges))
        struct.pack_into("<Q", source, 0, GRAPH)
        struct.pack_into("<Q", source, 56, self.base)
        required = self.oracle.workspace_size(nodes, edges)
        assert required <= self.base
        expected = self.oracle.reference(nodes, edges)
        with self.lock:
            out = self.invoke(name, bytes(source))
            self.oracle.assert_successful_buffers(expected, out, self.read(0, required))
        return out

    def audit(self):
        header = self.read(self.base, 128)
        values = struct.unpack("<16Q", header)
        assert values[0] == STATE
        assert values[1:3] == (self.entries, self.budget)
        count, used, retained, keylen, collecting, error = values[3:9]
        assert count <= self.entries and retained <= self.budget
        assert retained == used + count * 56 and keylen <= MAX_KEY
        assert collecting == error == 0 and values[13:] == (0, 0, 0)
        descriptors = self.read(self.base + DESCRIPTOR_START, count * 56)
        data_start = self.base + DESCRIPTOR_START + self.entries * 56
        data = self.read(data_start, used)
        keys = set()
        ends = 0
        heads = [0] * 65536
        for index in range(count):
            offset, length, previous = struct.unpack_from("<3Q", descriptors, index * 56)
            assert offset == ends and length <= MAX_KEY and offset + length <= used
            key = data[offset:offset + length]
            assert key not in keys
            keys.add(key)
            cursor = 0
            while cursor < len(key):
                assert len(key) - cursor >= 8
                n = int.from_bytes(key[cursor:cursor + 8], "big")
                cursor += 8
                assert n <= len(key) - cursor
                cursor += n
            assert cursor == len(key)
            digest = struct.pack(">4Q", *struct.unpack_from("<4Q", descriptors, index * 56 + 24))
            assert digest == hashlib.sha256(key).digest(), (index, "complete framed key digest")
            b = bucket(key)
            assert previous == heads[b]
            heads[b] = index + 1
            ends += length
        assert ends == used
        actual_heads = struct.unpack("<65536Q", self.read(self.base + BUCKET_START, 65536 * 8))
        assert actual_heads == tuple(heads)
        return {"entries": count, "retained_bytes": retained, "hits": values[9],
                "misses": values[10], "oversized": values[11],
                "complete_keys_sha256": hashlib.sha256(data).hexdigest(),
                "complete_descriptors_sha256": hashlib.sha256(descriptors).hexdigest()}

    def close(self):
        final = self.audit()
        self.control("destroy", 2)
        assert self.read(self.base, self.extent - self.base) == b"\0" * (self.extent - self.base)
        self.control("destroy_twice_rejected", 2, expected=INVALID)
        return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (55, 55))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    spec = importlib.util.spec_from_file_location("canonical_memo_original_raw",
                                                args.repo / "hia/tests/memory_projection_canonicalize_raw.py")
    raw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(raw)
    oracle = raw.ORACLE
    library = ctypes.CDLL(str(args.library))
    function = getattr(library, args.symbol)
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    report = {"schema": "codex.hia.canonical-memo.raw.v1", "passed": False,
              "symbol": args.symbol, "native_calls": 0, "skipped": 0, "retries": 0,
              "rust_executed": False, "capacity_qualified": False, "contexts": []}
    paths = [args.library.resolve(strict=True), args.repo / "hia/memory_projection_canonicalize.hepta",
             Path(__file__).resolve(), args.repo / "hia/tests/memory_projection_canonicalize_raw.py",
             raw.ORACLE_PATH]
    report["inputs"] = [raw.file_identity(path) for path in paths]
    report["case_groups"] = EXPECTED
    start = time.monotonic()
    try:
        context = Context(function, oracle)
        for group, name, nodes, edges in raw.positive_cases():
            context.graph("cold_" + group + "_" + name, nodes, edges)
            context.graph("warm_" + group + "_" + name, nodes, edges)
        first = context.audit()
        assert first["hits"] > 0 and first["misses"] > 0 and first["oversized"] > 0
        context.control("initialize_active_rejected", 1, MAX_ENTRIES, MAX_RETAINED, INVALID)
        context.control("unknown_action_rejected", 99, expected=INVALID)
        report["contexts"].append(context.close())
        del context

        for entries, budget in ((2, 512), (128, 1), (0, 0), (128, 2048)):
            context = Context(function, oracle, 65536, entries, budget)
            for iteration in range(5):
                nodes = [replace(oracle.Node(), label=f"capacity-{iteration}"), oracle.node_pair()[1]]
                context.graph(f"bounded_{entries}_{budget}_{iteration}", nodes, [oracle.Edge()])
            observed = context.audit()
            assert observed["entries"] <= entries and observed["retained_bytes"] <= budget
            context.graph("bounded_repeat_complete_input", oracle.node_pair(), [oracle.Edge()])
            report["contexts"].append(context.close())

        context = Context(function, oracle, 65536, 128, 32768)
        for offset, value in ((0, 0), (8, MAX_ENTRIES + 1), (16, MAX_RETAINED + 1),
                              (24, 129), (32, 32769), (40, 1), (48, MAX_KEY + 1),
                              (56, 1), (64, 1), (104, 1), (112, 1), (120, 1)):
            previous = word(context.read(context.base + offset, 8), 0)
            context.put(context.base + offset, value)
            context.control(f"reject_header_{offset}", 3, expected=INVALID)
            context.put(context.base + offset, previous)
        for label_length in (16320, 16321, 16384, 16385, 16448):
            nodes = [replace(oracle.Node(), label="x" * label_length + "尾"), oracle.node_pair()[1]]
            context.graph(f"key_extent_{label_length}", nodes, [oracle.Edge()])
            context.graph(f"key_extent_warm_{label_length}", nodes, [oracle.Edge()])
        report["contexts"].append(context.close())

        shared = Context(function, oracle, 65536, 4096, 1024 * 1024)
        def worker(number):
            for iteration in range(8):
                nodes = [replace(oracle.Node(), label=f"thread-{number}-{iteration}"), oracle.node_pair()[1]]
                shared.graph(f"concurrent_{number}_{iteration}", nodes, [oracle.Edge()])
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for future in [pool.submit(worker, n) for n in range(4)]:
                future.result()
        report["contexts"].append(shared.close())
        assert dict(Counter(row["group"] for row in RECORDS)) == EXPECTED
        assert len({(row["context"], row["name"]) for row in RECORDS}) == sum(EXPECTED.values())
        assert CONTEXT_COUNT == 7
        report["passed"] = True
    except BaseException as error:
        import traceback
        report["error"] = f"{type(error).__name__}: {error}"
        report["traceback"] = traceback.format_exc()
    finally:
        report["native_calls"] = len(RECORDS)
        report["native_attempts_observed"] = ATTEMPTS
        report["checks"] = RECORDS
        report["verified"] = dict(Counter(row["group"] for row in RECORDS))
        report["inputs_unchanged"] = report["inputs"] == [raw.file_identity(path) for path in paths]
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - start
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps({key: report.get(key) for key in ("passed", "native_calls", "elapsed_seconds", "error")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
