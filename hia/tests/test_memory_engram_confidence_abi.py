#!/usr/bin/env python3
"""Compare both confidence ABIs with the frozen original Rust u128 function."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import struct
import threading
import time

from automation_interval_math_oracle import command, identity
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "memory_engram_confidence"
SCALE, MAXIMUM, U64 = 1 << 32, 448, (1 << 64) - 1
INVALID, SHORT_OUTPUT = (1 << 32) - 1, (1 << 32) - 2


def request(pairs):
    return struct.pack("<4Q", 1, len(pairs), 0, 0) + b"".join(
        struct.pack("<2Q", activation, confidence) for activation, confidence in pairs)


def cases():
    edge = (0, 1, 2, (1 << 31) - 1, 1 << 31, (1 << 31) + 1,
            SCALE - 2, SCALE - 1, SCALE)
    for a, c in itertools.product(edge, repeat=2):
        yield "single-boundary", [(a, c)]
    for count in range(MAXIMUM + 1):
        yield "all-max", [(SCALE, SCALE)] * count
        yield "all-near-max", [(SCALE - 1, SCALE - 1)] * count
        yield "zero-weights", [(0, SCALE)] * count
        yield "alternating-extremes", [
            (edge[i % len(edge)], edge[(i * 7 + 3) % len(edge)])
            for i in range(count)
        ]
    rng = random.Random(0x20261217)
    for case in range(2048):
        count = rng.randrange(MAXIMUM + 1)
        pairs = []
        for _ in range(count):
            a = rng.choice(edge) if case % 3 == 0 else rng.randrange(SCALE + 1)
            c = rng.choice(edge) if case % 5 == 0 else rng.randrange(SCALE + 1)
            pairs.append((a, c))
        yield "seeded-random", pairs
    yield "early-rounded-products-differ", [(SCALE // 2, 1), (SCALE // 2, 1)]
    yield "ties-even-mean-differs", [(1, 1), (1, 2)]
    yield "max-width-unequal", [(SCALE, SCALE)] * 447 + [(SCALE - 1, 1)]


def malformed():
    one = request([(SCALE, SCALE)])
    maximum = request([(SCALE, SCALE)] * MAXIMUM)
    for size in range(len(one)):
        for capacity in (0, 24, 31):
            yield "truncated", one[:size], capacity
    for valid in (one, request([]), maximum):
        for size in range(1, 33):
            yield "trailing", valid + bytes(size), 24
    for offset, values in ((0, (0, 2, U64)), (16, (1, U64)), (24, (1, U64))):
        for value in values:
            raw = bytearray(maximum)
            struct.pack_into("<Q", raw, offset, value)
            for capacity in (0, 1, 23, 24, 31):
                yield "header-before-capacity", bytes(raw), capacity
    for value in (0, 1, 447, 449, 512, U64):
        raw = bytearray(maximum)
        struct.pack_into("<Q", raw, 8, value)
        for capacity in (0, 23, 24):
            yield "count-or-extent", bytes(raw), capacity
    for index, field, value in itertools.product((0, 447), (0, 1), (SCALE + 1, 1 << 63, U64)):
        raw = bytearray(maximum)
        struct.pack_into("<Q", raw, 32 + index * 16 + field * 8, value)
        for capacity in (0, 1, 23, 24, 31):
            yield "early-or-last-invalid-record", bytes(raw), capacity


class Guard:
    def __init__(self, body):
        self.size = len(body)
        self.raw = (ctypes.c_ubyte * (33 + self.size + 49))()
        ctypes.memset(self.raw, 0xA5, len(self.raw))
        if body:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, body, self.size)
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, expected, code, label, capacity, workspace=37, reused=None):
        source = Guard(raw)
        output = Guard(bytes([0x6D]) * capacity)
        scratch = reused if reused is not None else Guard(bytes([0x57]) * workspace)
        assert scratch.size == workspace
        before = tuple(bytes(item.raw) for item in (source, output, scratch))
        actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                               scratch.pointer, workspace)
        wanted = before[1] if expected is None else (
            before[1][:33] + expected + before[1][33 + len(expected):])
        record = dict(label=label, input_bytes=len(raw), capacity=capacity, workspace=workspace,
                      expected_code=code, actual_code=actual,
                      output_matches=bytes(output.raw) == wanted,
                      source_unchanged=bytes(source.raw) == before[0],
                      workspace_unchanged=bytes(scratch.raw) == before[2])
        passed = actual == code and all(record[key] for key in
                                       ("output_matches", "source_unchanged", "workspace_unchanged"))
        if not passed:
            record.update(request_hex=raw.hex(), expected_hex=None if expected is None else expected.hex(),
                          actual_output_hex=bytes(output.raw).hex(), workspace_hex=bytes(scratch.raw).hex())
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert passed, record


def original_git_read(git, arguments, work, label, report):
    saved = {key: value for key, value in os.environ.items() if key.startswith("GIT_")}
    for key in saved:
        del os.environ[key]
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                      GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                      GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    try:
        return command([git, "--literal-pathspecs", "--no-replace-objects",
                        "-c", "core.fsmonitor=false", "-C", ROOT, *arguments],
                       work, label, report)
    finally:
        for key in tuple(os.environ):
            if key.startswith("GIT_"):
                del os.environ[key]
        os.environ.update(saved)


def admit_reference(report, work):
    fixture = HERE / "fixtures" / MODULE
    manifest_path = fixture / "source.json"
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["schema"] == "codex.hia.memory-engram-confidence-original-rust.v1"
    assert len(manifest["files"]) == 3 and {row["name"] for row in manifest["files"]} == {
        "active_confidence.rs", "fixed.rs", "reference.rs"}
    for row in manifest["files"]:
        path = fixture / row["name"]
        data = path.read_bytes()
        assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
        report["inputs"][str(path.resolve())] = row["sha256"]
    original = (fixture / "active_confidence.rs").read_bytes()
    source = manifest["source_authority"]
    assert source["revision"] == "20b6b7023f0c3308001e6ac40769129c9ee5b4c1"
    assert source["path"] == "codex-rs/hepta-memory-retrieval/src/engram.rs"
    assert manifest["original_function"] == {
        "name": "active_confidence", "bytes": len(original), "sha256": hashlib.sha256(original).hexdigest()}
    git = Path(shutil.which("git")).resolve(strict=True)
    report["inputs"][str(git)] = identity(git)["sha256"]
    original_git_read(git, ["merge-base", "--is-ancestor", source["revision"], "HEAD"],
                      work, "original-source-ancestor", report)
    witness_path = original_git_read(git, ["cat-file", "blob", source["revision"] + ":" + source["path"]],
                                     work, "original-source-blob", report)
    witness = witness_path.read_bytes()
    assert len(witness) == source["bytes"] and hashlib.sha256(witness).hexdigest() == source["sha256"]
    assert hashlib.sha1(b"blob " + str(len(witness)).encode() + b"\0" + witness).hexdigest() == source["git_blob"]
    report["original_source_object"] = identity(witness_path)
    types = manifest["fixed_type_authority"]
    assert types["path"] == "codex-rs/hepta-types/src/fixed.rs"
    types_path = original_git_read(git, ["cat-file", "blob", source["revision"] + ":" + types["path"]],
                                   work, "original-fixed-types-blob", report)
    fixed = types_path.read_bytes()
    assert fixed == (fixture / "fixed.rs").read_bytes()
    assert len(fixed) == types["bytes"] and hashlib.sha256(fixed).hexdigest() == types["sha256"]
    assert hashlib.sha1(b"blob " + str(len(fixed)).encode() + b"\0" + fixed).hexdigest() == types["git_blob"]
    report["original_fixed_types_object"] = identity(types_path)
    current = ROOT / "codex-rs/hepta-memory-retrieval/src/engram.rs"
    assert witness.count(original) == 1 and current.read_bytes().count(original) == 1
    report["inputs"][str(current.resolve())] = identity(current)["sha256"]
    report["inputs"][str(manifest_path.resolve())] = identity(manifest_path)["sha256"]
    report["original_function"] = manifest["original_function"]
    report["reference_scope"] = manifest["scope"]
    return fixture / "reference.rs"


def run(args, report):
    work = args.report.with_suffix(".work")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    reference = admit_reference(report, work)
    for path in (Path(__file__), HERE / "automation_interval_math_oracle.py",
                 HERE.parent / (MODULE + ".buffer_contract.json")):
        report["inputs"][str(path.resolve())] = identity(path)["sha256"]
    rustc = args.rustc.resolve(strict=True)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    tools = {rustc, (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(path.resolve(strict=True) for pattern in ("*rustc_driver*", "*LLVM*")
                 for path in (sysroot / "lib").glob(pattern))
    assert any("rustc_driver" in str(path) for path in tools)
    report["reference_tool_inputs"] = {str(path): identity(path) for path in sorted(tools)}
    report["inputs"].update({path: row["sha256"] for path, row in report["reference_tool_inputs"].items()})
    corpus = list(cases())
    assert len(corpus) == 3928
    frames = [request(pairs) for _, pairs in corpus]
    input_path = work / "reference-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["reference_input"] = identity(input_path)
    answers = []
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / ("reference-" + name)
        command([rustc, "--edition=2024", "--crate-name", "memory_engram_confidence_reference",
                 "-C", "opt-level=" + opt, "-C", "overflow-checks=" + checks,
                 reference, "-o", binary], work, "compile-" + name, report)
        report["inputs"][str(binary)] = identity(binary)["sha256"]
        output = command([binary], work, "reference-" + name, report, input_path).read_bytes()
        assert len(output) == len(corpus) * 24
        replies = [output[offset:offset + 24] for offset in range(0, len(output), 24)]
        for reply in replies:
            version, tag, value = struct.unpack("<3Q", reply)
            assert version == 1 and ((tag == 0 and value <= SCALE) or (tag == 1 and value == 0))
        answers.append(replies)
    assert answers[0] == answers[1] and recheck_inputs(report)
    report.update(reference_cases=len(corpus), reference_source=identity(reference),
                  original_rust_oracle_executed=True,
                  reference_case_groups=dict(Counter(label for label, _ in corpus)), native_symbols=[])
    for filename, symbol in ((MODULE + ".so", "f0"),
                             ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)):
        library = directory / filename
        assert str(library) in report["inputs"], "native artifact was not admitted"
        transcript = work / (symbol + ".jsonl")
        result = dict(filename=filename, symbol=symbol, transcript_path=str(transcript))
        report["native_symbols"].append(result)
        with transcript.open("x") as stream:
            probe = Probe(library, symbol, stream)
            result["counts"] = probe.counts
            for index, ((label, _), raw, reply) in enumerate(zip(corpus, frames, answers[0], strict=True)):
                probe.call(raw, reply, 24, f"reference/{index}-{label}", 24 + index % 19,
                           workspace=(0, 37, 61)[index % 3])
            for index, (label, raw, capacity) in enumerate(malformed()):
                probe.call(raw, None, INVALID, f"malformed/{index}-{label}", capacity)
            examples = (request([]), request([(SCALE, SCALE)]),
                        request([(SCALE, SCALE)] * MAXIMUM), request([(0, SCALE)] * MAXIMUM))
            for index, raw in enumerate(examples):
                for capacity in range(24):
                    probe.call(raw, None, SHORT_OUTPUT, f"output-short/{index}-{capacity}", capacity)
            for capacity in (24, 25, 31, 128):
                probe.call(examples[0], struct.pack("<3Q", 1, 0, 0), 24, "empty", capacity)
                probe.call(examples[3], struct.pack("<3Q", 1, 1, 0), 24, "zero-weight", capacity)
            reused = Guard(bytes([0x79]) * 61)
            for index in range(32):
                chosen = index * 29 % len(corpus)
                probe.call(frames[chosen], answers[0][chosen], 24, f"workspace-reuse/{index}",
                           24, reused.size, reused)
            def concurrent(index):
                chosen = index * 71 % len(corpus)
                probe.call(frames[chosen], answers[0][chosen], 24, f"concurrent/{index}", 24)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(64)))
        result["transcript"] = identity(transcript)
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
    assert report["native_calls"] == 8962
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    started = time.monotonic()
    report = dict(schema="codex.hia.memory-engram-confidence-abi.v1", passed=False,
                  semantic_reference="Exact frozen original Rust u128 active_confidence and original Q32 types",
                  original_rust_oracle_executed=False, product_runtime_qualification=False,
                  skipped=0, retries=0)
    try:
        run(args, report)
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["native_calls"] = sum(sum(row.get("counts", {}).values())
                                     for row in report.get("native_symbols", []))
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "reference_cases", "native_calls")}))


if __name__ == "__main__":
    main()
