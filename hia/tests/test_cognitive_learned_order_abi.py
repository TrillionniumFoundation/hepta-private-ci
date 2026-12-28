#!/usr/bin/env python3
"""Differential, framing and memory-boundary checks for the native learned-order selector."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from cognitive_learned_order_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MINIMUM, MAXIMUM = -(1 << 63), (1 << 63) - 1
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(scores):
    return words(1, len(scores)) + struct.pack('<' + 'q' * len(scores), *scores)


def cases():
    import itertools
    yield 'empty', request([])
    edge = (MINIMUM, MINIMUM + 1, -(1 << 32), -1, 0, 1, 1 << 32, MAXIMUM - 1, MAXIMUM)
    for count in (1, 2, 3):
        for scores in itertools.product(edge, repeat=count):
            yield 'signed-boundary-product', request(scores)
    for scores in itertools.permutations((MINIMUM, -1, 0, 1, MAXIMUM)):
        yield 'all-sign-boundary-permutations', request(scores)
    for count in (2, 3, 7, 8, 9, 31, 32, 33, 127, 128, 129, 511, 512, 513, 1023, 1024):
        for value in (MINIMUM, -1, 0, MAXIMUM):
            yield 'heap-boundary-stable-ties', request([value] * count)
        yield 'ascending', request(range(-count // 2, -count // 2 + count))
        yield 'descending', request(range(count // 2, count // 2 - count, -1))
        yield 'alternating-sign-extremes', request([MINIMUM if i % 2 else MAXIMUM for i in range(count)])
    rng = random.Random(0x4C4541524E4544)
    for iteration in range(512):
        count = rng.randrange(1025)
        scores = ([rng.choice(edge) for _ in range(count)] if iteration % 2
                  else [rng.randrange(MINIMUM, MAXIMUM + 1) for _ in range(count)])
        yield 'full-width-random-or-ties', request(scores)


def originals(binary, corpus, work):
    data = b"".join(words(len(raw)) + raw for _, raw in corpus)
    (work / "original-input.bin").write_bytes(data)
    result = subprocess.run([str(binary)], input=data, capture_output=True, timeout=120)
    (work / "original-output.bin").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Rust selector failed")
    offset, expected = 0, []
    for _ in corpus:
        require(offset + 8 <= len(result.stdout), "missing original result")
        length = struct.unpack_from("<Q", result.stdout, offset)[0]
        offset += 8
        require(offset + length <= len(result.stdout), "truncated original result")
        expected.append(result.stdout[offset:offset + length])
        offset += length
    require(offset == len(result.stdout), "extra original output")
    return expected


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, raw, expected, status, capacity, work_size, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (raw, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity, pointers[2], work_size)
        require(returned == status, f"learned-order native status differs: {returned} != {status}")
        require(bytes(buffers[0]) == before[0], "selector changed source or source guards")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, "selector changed result, unused output or guards")
        require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                and buffers[2][-len(GUARD):] == before[2][-len(GUARD):], "workspace guard changed")
        if returned in (INVALID, SHORT):
            require(bytes(buffers[2]) == before[2], "selector wrote workspace on refusal")
        else:
            count = struct.unpack_from("<Q", raw, 8)[0]
            end = len(GUARD) + count * 8
            require(buffers[2][end:] == before[2][end:], "selector changed unused workspace")
        return returned


QUALIFICATION_PATHS = (
    'codex-rs/hepta-agentd/src/cognitive_ranker.rs',
    'codex-rs/hepta-agentd/src/cognitive_ranker_tests.rs',
    'codex-rs/hepta-agentd/src/cognitive_context_core.rs',
    'codex-rs/hepta-agentd/src/cognitive_learned_order_native.rs',
    'codex-rs/hepta-agentd/src/cognitive_learned_order_native_tests.rs',
    'codex-rs/utils/hia-native/src/learned_order.rs',
    'hia/tests/cognitive_learned_order_original.py',
    'hia/tests/fixtures/cognitive_learned_order/cognitive_ranker.rs.txt',
    'hia/tests/test_cognitive_learned_order_abi.py',
    'codex-rs/hepta-agentd/src/cognitive_context.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_order_native.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_order_native_tests.rs',
    'codex-rs/hepta-memory-retrieval/Cargo.toml',
    'codex-rs/hepta-memory/Cargo.toml',
    'codex-rs/hepta-agentd/Cargo.toml',
    'codex-rs/Cargo.lock',
    'hia/joint_module_roles.json',
    'codex-rs/hepta-memory-retrieval/src/generator.rs',
    'codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs',
    'codex-rs/utils/hia-native/Cargo.toml',
    'codex-rs/utils/hia-native/build.rs',
    'codex-rs/utils/hia-native/src/lib.rs',
    'codex-rs/hepta-memory-retrieval/src/engram.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/decision.rs',
    'codex-rs/hepta-memory-retrieval/src/decision_tests.rs',
    'codex-rs/hepta-types/src/fixed.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_active_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_sparse_order.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_sparse_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_coverage.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_coverage_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_abs_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_confidence.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_confidence_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_rank_inhibition.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_rank_inhibition_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_path_order.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_path_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_channel_order.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_channel_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generator_order.rs',
    'codex-rs/hepta-memory-retrieval/src/generator_order_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generator_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_support_strength.rs',
    'codex-rs/hepta-memory-retrieval/src/engram_support_strength_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_reference.rs',
    'codex-rs/hepta-agentd/src/cognitive_rank_batch_native.rs',
    'codex-rs/hepta-agentd/src/cognitive_rank_batch_values_tests.rs',
    'codex-rs/hepta-memory-retrieval/src/candidate_union_order_native.rs',
    'codex-rs/hepta-memory-retrieval/src/generation_bound_order_tests.rs',
)


def current_sources(report):
    contract_path = ROOT / "hia/cognitive_learned_order.buffer_contract.json"
    source = ROOT / "hia/cognitive_learned_order.hepta"
    contract = json.loads(contract_path.read_bytes())
    require(contract["source_sha256"] == sha(source)
            and contract["source_bytes"] == source.stat().st_size, "current selector source differs")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current learned-order inventory differs")
    bound = {str(source): sha(source), str(contract_path): sha(contract_path)}
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "current selector source changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        bound[str(path)] = row["sha256"]
    require(json.loads((ROOT / "hia/toolchain.json").read_bytes())["revision"]
            == contract["hepta_revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a"
            and json.loads((ROOT / "hia/toolchain.json").read_bytes())["bootstrap_sha256"]
            == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a", "current selector parent/compiler differs")
    report["current_qualification_sources"] = rows
    return bound


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "learned-order selector report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.cognitive-learned-order-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "failed": 0, "skipped": 0,
              "scope": "Stable ordering of existing signed FixedQ32 predictions; the existing model, artifact registry, source admission and state writers remain authoritative."}
    try:
        source = ROOT / "hia/cognitive_learned_order.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_cognitive_learned_order.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["cognitive_learned_order"]
            require(component["source_sha256"] == sha(source), "selector source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "selector library differs from build")
            symbol = "codex_hia_cognitive_learned_order"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            report["development_scope"] = "Isolated native differential execution; no complete build or product admission."
        bound = {str(path): sha(path) for path in (
            source, library, Path(__file__).resolve(),
            ROOT / "hia/tests/cognitive_learned_order_original.py")}
        bound.update(current_sources(report))
        report["source_and_library"] = bound
        original, fixture_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        expected = originals(original, corpus, work)
        report["input_sha256"] = sha(work / "original-input.bin")
        report["original_output_sha256"] = sha(work / "original-output.bin")
        probe = Probe(library, symbol)
        for (label, raw), reply in zip(corpus, expected, strict=True):
            count = struct.unpack_from("<Q", raw, 8)[0]
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(raw, reply, len(reply), 16 + count * 8 + extra, count * 8 + extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        literal = request([MINIMUM, MAXIMUM, -1, 0, MAXIMUM, MINIMUM, 0])
        literal_reply = words(1, 7, 1, 4, 3, 6, 2, 0, 5)
        probe.call(literal, literal_reply, len(literal_reply), len(literal_reply), 56)
        report["native_calls"] += 1
        for count in (0, 1, 1024):
            raw = request([MINIMUM] * count)
            for capacity in sorted({0, 1, 7, 15, 16 + count * 8 - 1}):
                probe.call(raw, None, SHORT, capacity, count * 8)
                report["native_calls"] += 1
            if count:
                for size in sorted({0, 1, 7, count * 8 - 1}):
                    probe.call(raw, None, SHORT, 16 + count * 8, size)
                    report["native_calls"] += 1
        malformed = [literal[:length] for length in range(len(literal))]
        malformed += [literal + b"\0", literal + b"\0" * 8]
        for offset, value in ((0, 0), (0, 2), (0, (1 << 64) - 1), (8, 1025), (8, (1 << 64) - 1)):
            raw = bytearray(literal)
            struct.pack_into("<Q", raw, offset, value)
            malformed.append(bytes(raw))
        for raw in malformed:
            for capacity in (0, 72):
                probe.call(raw, None, INVALID, capacity, 56)
                report["native_calls"] += 1
        report["malformed_cases"] = len(malformed)
        def concurrent(index):
            (_, raw), reply = list(zip(corpus, expected))[index * 7]
            count = struct.unpack_from("<Q", raw, 8)[0]
            return probe.call(raw, reply, len(reply), 16 + count * 8, count * 8)
        with ThreadPoolExecutor(max_workers=8) as pool:
            require(len(list(pool.map(concurrent, range(64)))) == 64, "concurrent calls incomplete")
        report["concurrent_calls"] = 64
        report["native_calls"] += 64
        require(all(sha(path) == digest for path, digest in {**bound, **fixture_inputs}.items()),
                "source, oracle fixture or machine code changed during qualification")
        require(sha(original) == report["original"]["binary_sha256"],
                "original learned-order oracle binary changed during qualification")
        require(sha(original.with_suffix(".rs")) == report["original"]["harness_sha256"],
                "original learned-order oracle harness changed during qualification")
        if args.library_dir is not None:
            require(recheck_inputs(report), "native build inputs changed during qualification")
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
