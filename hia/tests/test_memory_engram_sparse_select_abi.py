#!/usr/bin/env python3
"""Compare both Engram sparse-selection ABIs with independent Rust group sorting."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import itertools
import json
from pathlib import Path
import random
import struct
import threading
import time

from automation_interval_math_oracle import command, identity
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "memory_engram_sparse_select"
ONE, U64 = 1 << 32, (1 << 64) - 1
INVALID, SHORT_OUTPUT, SHORT_WORKSPACE = (1 << 32) - 1, (1 << 32) - 2, (1 << 32) - 3


def request(rows, per_population=64, active_limit=448, inhibition=0):
    return struct.pack("<5Q", 1, len(rows), per_population, active_limit, inhibition) + b"".join(
        struct.pack("<Qq", population, value) for population, value in rows)


def cases():
    values = (-(1 << 63), -ONE, -1, 0, 1, ONE - 1, ONE, ONE + 1, (1 << 63) - 1)
    yield "empty", request([])
    for population, value in itertools.product(range(7), values):
        yield "signed-boundary", request([(population, value)])
    for count, per_population, active_limit, inhibition in itertools.product(
            (0, 1, 7, 63, 64, 65, 447, 448, 449, 4095, 4096),
            (1, 3, 63, 64), (1, 7, 448), (0, ONE // 63, ONE)):
        rows = [(ordinal % 7, values[(ordinal * 5 + count) % len(values)])
                for ordinal in range(count)]
        yield "crossed-cutoffs", request(rows, per_population, active_limit, inhibition)
    for population, count, per_population in itertools.product(range(7), (63, 64, 65), (1, 64)):
        yield "one-population-ties", request([(population, ONE)] * count, per_population)
    for active_limit, inhibition in itertools.product((1, 7, 447, 448), (0, 1, ONE)):
        yield "all-populations-ties", request([(ordinal % 7, ONE) for ordinal in range(455)],
                                             64, active_limit, inhibition)
    yield "rank-before-clamp", request([(0, ONE + 1), (0, ONE + 2), (1, ONE)], 1, 1)
    yield "global-rank-after-inhibition", request([(0, ONE), (0, ONE), (1, ONE - 1)],
                                                 2, 2, ONE // 2)
    rng = random.Random(0x454E4752414D5350)
    for index in range(256):
        rows = [(rng.randrange(7), rng.choice(values) if index % 2 else rng.randrange(ONE + 1))
                for _ in range(rng.randrange(193))]
        yield "deterministic-random", request(rows, rng.randrange(1, 65),
                                              rng.randrange(1, 449), rng.randrange(ONE + 1))


def malformed():
    frame = request([(0, 1), (3, -1), (6, ONE)])
    for length in range(len(frame)):
        yield frame[:length]
    yield frame + b"\0"
    yield frame + bytes(16)
    for offset, values in ((0, (0, 2, U64)), (8, (2, 4, 4097, U64)),
                           (16, (0, 65, U64)), (24, (0, 449, U64)),
                           (32, (ONE + 1, U64))):
        for value in values:
            yield frame[:offset] + struct.pack("<Q", value) + frame[offset + 8:]
    for ordinal, population in itertools.product(range(3), (7, U64)):
        offset = 40 + 16 * ordinal
        yield frame[:offset] + struct.pack("<Q", population) + frame[offset + 8:]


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

    def call(self, raw, expected, code, label, capacity, workspace, reused=None):
        source = Guard(raw)
        output = Guard(bytes([0x6D]) * capacity)
        scratch = reused if reused is not None else Guard(bytes([0x57]) * workspace)
        assert scratch.size == workspace
        before = tuple(bytes(item.raw) for item in (source, output, scratch))
        actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                               scratch.pointer, workspace)
        wanted = before[1] if expected is None else (
            before[1][:33] + expected + before[1][33 + len(expected):])
        valid_output = bytes(output.raw) == wanted
        unchanged_input = bytes(source.raw) == before[0]
        if expected is None:
            valid_workspace = bytes(scratch.raw) == before[2]
        else:
            used = 56 + 16 * struct.unpack_from("<Q", raw, 8)[0]
            valid_workspace = (bytes(scratch.raw)[:33] == before[2][:33]
                               and bytes(scratch.raw)[33 + used:] == before[2][33 + used:])
        record = dict(label=label, input_bytes=len(raw), capacity=capacity, workspace=workspace,
                      expected_code=code, actual_code=actual, output_matches=valid_output,
                      source_unchanged=unchanged_input, workspace_bounds_valid=valid_workspace)
        if actual != code or not (valid_output and unchanged_input and valid_workspace):
            record.update(request_hex=raw.hex(), expected_hex=None if expected is None else expected.hex(),
                          actual_output_hex=bytes(output.raw).hex(), workspace_hex=bytes(scratch.raw).hex())
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == code and valid_output and unchanged_input and valid_workspace, record


def run(args, report):
    work = args.report.with_suffix(".work")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    reference = HERE / ("fixtures/" + MODULE + "/reference.rs")
    for path in (Path(__file__), reference, HERE / "automation_interval_math_oracle.py",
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
    input_path = work / "reference-input.bin"
    input_path.write_bytes(b"".join(raw for _, raw in corpus))
    report["reference_input"] = identity(input_path)
    answers = []
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / ("reference-" + name)
        command([rustc, "--edition=2024", "--crate-name", "memory_engram_sparse_reference",
                 "-C", "opt-level=" + opt, "-C", "overflow-checks=" + checks,
                 reference, "-o", binary], work, "compile-" + name, report)
        report["inputs"][str(binary)] = identity(binary)["sha256"]
        output = command([binary], work, "reference-" + name, report, input_path).read_bytes()
        replies, offset = [], 0
        for _, raw in corpus:
            count = struct.unpack_from("<Q", raw, 8)[0]
            end = offset + 16 + 8 * count
            reply = output[offset:end]
            assert len(reply) == 16 + 8 * count and struct.unpack_from("<2Q", reply) == (1, count)
            assert all(0 <= value[0] <= ONE for value in struct.iter_unpack("<Q", reply[16:]))
            replies.append(reply)
            offset = end
        assert offset == len(output)
        answers.append(replies)
    assert answers[0] == answers[1] and recheck_inputs(report)
    report.update(reference_cases=len(corpus), reference_source=identity(reference),
                  independent_rust_reference_executed=True,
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
            for index, ((label, raw), reply) in enumerate(zip(corpus, answers[0], strict=True)):
                count = struct.unpack_from("<Q", raw, 8)[0]
                probe.call(raw, reply, len(reply), f"reference/{index}-{label}",
                           len(reply) + index % 17, 56 + 16 * count + index % 11)
            for index, raw in enumerate(malformed()):
                for capacity, workspace in ((0, 0), (39, 103), (40, 104), (73, 121)):
                    probe.call(raw, None, INVALID, f"malformed/{index}", capacity, workspace)
            for count in (0, 1, 7):
                raw = request([(index % 7, ONE) for index in range(count)])
                output_size, work_size = 16 + 8 * count, 56 + 16 * count
                for capacity in range(output_size):
                    for workspace in (0, work_size):
                        probe.call(raw, None, SHORT_OUTPUT, f"output-short/{count}-{capacity}",
                                   capacity, workspace)
                for workspace in range(work_size):
                    probe.call(raw, None, SHORT_WORKSPACE, f"workspace-short/{count}-{workspace}",
                               output_size, workspace)
            reused = Guard(bytes([0x79]) * (56 + 16 * 4096 + 17))
            for index in range(32):
                chosen = index * 29 % len(corpus)
                _, raw = corpus[chosen]
                reply = answers[0][chosen]
                probe.call(raw, reply, len(reply), f"workspace-reuse/{index}",
                           len(reply), reused.size, reused)
            def concurrent(index):
                chosen = index * 71 % len(corpus)
                _, raw = corpus[chosen]
                reply = answers[0][chosen]
                count = struct.unpack_from("<Q", raw, 8)[0]
                probe.call(raw, reply, len(reply), f"concurrent/{index}",
                           len(reply), 56 + 16 * count)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(64)))
        result["transcript"] = identity(transcript)
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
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
    report = dict(schema="codex.hia.memory-engram-sparse-select-abi.v1", passed=False,
                  semantic_reference="Independent Rust group sorting and i128 rank inhibition",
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
