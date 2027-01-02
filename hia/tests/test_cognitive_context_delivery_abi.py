#!/usr/bin/env python3
"""Qualify the real Agentd delivery decision against frozen Rust and serde JSON."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from cognitive_context_delivery_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
U64_MAX = (1 << 64) - 1
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def cases():
    for budget in (1024, 1025, 8192, 8193, 1 << 32, U64_MAX):
        ceiling = budget - 1024
        for limit in range(1, 5):
            for count in range(1, limit + 1):
                for size in sorted({0, 1, max(0, ceiling - 1), ceiling, ceiling + 1, U64_MAX}):
                    yield words(1, size, count, limit, budget)
    rng = random.Random(0x44454C49564552)
    for _ in range(2048):
        limit = rng.randrange(1, 5)
        budget = rng.choice((8192, rng.randrange(1024, U64_MAX + 1)))
        yield words(1, rng.randrange(U64_MAX + 1), rng.randrange(1, limit + 1), limit, budget)


def scenarios():
    samples = [
        ("empty", []), ("small", ["one", "two", "three", "four", "fifth must stay unmaterialized"]),
        ("oversize-then-small", ["x" * 8192, "a", "b"]),
        ("escaped-then-small", ['"\\\n\r\t\0' * 1000, "small"]),
        ("unicode", ["汉字🙂" * 300, "مرحبا" * 200, "é" * 500, "tail"]),
        ("unicode-oversize-then-small", ["界🙂" * 2000, "小", "tail"]),
        ("later-oversize-continue", ["first", "\\" * 5000, "after oversized", "fourth"]),
        *((f"exact-json-edge-{size}", ["x" * size, "tail"]) for size in (6823, 6824, 6825)),
    ]
    return [{"name": f"{name}-limit-{limit}", "limit": limit, "contents": contents}
            for name, contents in samples for limit in range(1, 5)]


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, status=16, capacity=16, work_size=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], work_size)
        require(returned == status, f"delivery returned {returned}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "delivery changed source or its guards")
        require(buffers[1] == wanted, "delivery changed reply, unused output or its guards")
        require(bytes(buffers[2]) == before[2], "delivery changed workspace or its guards")
        return bytes(buffers[1][len(GUARD):len(GUARD) + 16])


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "delivery report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.cognitive-context-delivery-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "failed": 0, "skipped": 0,
              "scope": "Post-serialization budget-before-limit decision only. Rust retains owner admission, order, exact JSON, pop/continue/break, final receipts, revalidation and learning."}
    try:
        source = ROOT / "hia/cognitive_context_delivery.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_cognitive_context_delivery.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["cognitive_context_delivery"]
            require(component["source_sha256"] == sha(source), "delivery source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "delivery library differs from build")
            symbol = "codex_hia_cognitive_context_delivery"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            report["development_scope"] = "Isolated native proof; complete locked build and Agentd execution are not qualified."
        bound = {str(path): sha(path) for path in (source, library, Path(__file__).resolve())}
        report["source_and_library"] = bound
        binary, original_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        raw = b"".join(corpus)
        (work / "original-input.bin").write_bytes(raw)
        result = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=60)
        (work / "original-output.bin").write_bytes(result.stdout)
        (work / "original.stderr").write_bytes(result.stderr)
        require(result.returncode == 0 and len(result.stdout) == len(corpus) * 16,
                "original delivery branch execution failed")
        expected = [result.stdout[i:i + 16] for i in range(0, len(result.stdout), 16)]
        probe = Probe(library, symbol)
        for frame, reply in zip(corpus, expected, strict=True):
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(frame, reply, capacity=16 + extra, work_size=extra, fill=fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        json_input = json.dumps(scenarios(), ensure_ascii=False).encode()
        (work / "json-input.json").write_bytes(json_input)
        serialized = subprocess.run([str(binary), "json-scenarios"], input=json_input,
                                    capture_output=True, timeout=60)
        (work / "json-output.json").write_bytes(serialized.stdout)
        (work / "json.stderr").write_bytes(serialized.stderr)
        require(serialized.returncode == 0, "original serde JSON scenarios failed")
        observed = json.loads(serialized.stdout)
        require(len(observed) == len(scenarios()), "JSON scenario inventory differs")
        edge_sizes = {scenario["steps"][0]["request"][1] for scenario in observed
                      if scenario["name"].startswith("exact-json-edge-")}
        require(edge_sizes == {7167, 7168, 7169}, "real serde JSON budget edges changed")
        for scenario in observed:
            selected = []
            for index, step in enumerate(scenario["steps"]):
                reply = probe.call(words(*step["request"]), words(1, step["action"]))
                action = struct.unpack_from("<Q", reply, 8)[0]
                if action != 0:
                    selected.append(f"memory-{step['index']}")
                if action == 2:
                    require(index + 1 == len(scenario["steps"]), "delivery stopped at a different item")
                report["native_calls"] += 1
            require(selected == scenario["selected_ids"], "native ordered JSON delivery differs")
        report["serialization_scenarios"] = len(observed)
        report["serialized_output_sha256"] = sha(work / "json-output.json")
        literal = words(1, 7169, 1, 1, 8192)
        probe.call(literal, words(1, 0))
        report["native_calls"] += 1
        for capacity in range(16):
            probe.call(literal, None, SHORT, capacity, 13)
            report["native_calls"] += 1
        malformed = [literal[:size] for size in range(40)] + [literal + b"x"]
        for index, value in ((0, 0), (0, 2), (2, 0), (2, 2), (3, 0), (3, 5),
                             (3, U64_MAX), (4, 0), (4, 1023)):
            changed = list(struct.unpack("<5Q", literal))
            changed[index] = value
            malformed.append(words(*changed))
        for frame in malformed:
            for capacity in (0, 16):
                probe.call(frame, None, INVALID, capacity, 17)
                report["native_calls"] += 1
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda i: probe.call(corpus[i * 7], expected[i * 7]), range(32)))
        require(len(results) == 32, "parallel delivery calls incomplete")
        report["concurrent_calls"] = 32
        report["native_calls"] += 32
        require(sha(binary) == report["original"]["binary_sha256"]
                and sha(work / "oracle/src/main.rs") == report["original"]["harness_sha256"],
                "original delivery oracle or generated harness changed")
        require(all(sha(path) == digest for path, digest in {**bound, **original_inputs}.items()),
                "delivery source, frozen Rust, dependency lock or native artifact changed")
        if args.library_dir is not None:
            require(recheck_inputs(report), "complete native build inputs changed")
        report["passed"] = True
    except Exception:
        report["failed"] += 1
        report["error"] = traceback.format_exc()
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
