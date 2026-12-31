#!/usr/bin/env python3
"""Qualify complete sparse Q24 successor and the frozen real Rust public API."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import struct
import subprocess
import traceback

from neuron_sparse_original import ROOT, build_original, require, sha
from neuron_sparse_cases import E, H, Q, WORD_MAX, cases, request, words

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, status, capacity, work_size, work_used, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill])*capacity, bytes([fill ^ 0xFF])*work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte*len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(source), pointers[1], capacity,
                                 pointers[2], work_size)
        require(returned == status, f"Neuron ABI returned {returned}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD)+len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "Neuron ABI changed source or its guards")
        require(buffers[1] == wanted, "Neuron ABI changed reply, unused output or guards")
        require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                and buffers[2][len(GUARD)+work_used:] == before[2][len(GUARD)+work_used:],
                "Neuron ABI changed unused workspace or its guards")


def malformed_cases():
    valid = request(previous=True)
    yield from (valid[:size] for size in range(len(valid)))
    yield valid + b"x"
    values = list(struct.unpack("<" + "Q"*(len(valid)//8), valid))
    changes = [(0, 0), (0, 2), (1, 0), (1, 4), (1, 257), (1, WORD_MAX),
               (2, 0), (2, 2), (2, WORD_MAX), (3, 4097), (3, WORD_MAX),
               (4, 2), (4, WORD_MAX), (11, -H-1), (12, H+1)]
    changes += [(i, value) for i in range(5, 11) for value in (-1, Q+1, WORD_MAX)]
    for i, value in changes:
        changed = values.copy()
        changed[i] = value
        yield words(*changed)
    for vector, bounds in enumerate(((-H, H), (-H, H), (-H, H),
                                     (0, H), (0, Q), (-H, H), (-E, E))):
        for value in (bounds[0]-1, bounds[1]+1, -(1 << 63), (1 << 63)-1):
            changed = values.copy()
            changed[13+5*vector+4] = value
            yield words(*changed)
    yield request(previous=True, minimum=1, maximum=0)
    yield request(previous=True, minimum=1, maximum=H)
    yield request(previous=True, minimum=-H, maximum=-1)
    edge_frame = request(previous=True, edges=[(0, 1, Q)])
    values = list(struct.unpack("<" + "Q"*(len(edge_frame)//8), edge_frame))
    for i, value in ((48, 5), (48, WORD_MAX), (49, 5), (49, 0), (50, -1), (50, Q+1)):
        changed = values.copy()
        changed[i] = value
        yield words(*changed)


def run_raw(work, library, symbol, report):
    case_path = Path(__file__).resolve().with_name("neuron_sparse_cases.py")
    bound = {str(path): sha(path) for path in (case_path, Path(__file__).resolve())}
    binary, original_inputs = build_original(work / "oracle", report)
    corpus = list(cases())
    payload = b"".join(words(len(frame)) + frame for frame in corpus)
    (work / "original-input.bin").write_bytes(payload)
    original = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=180)
    (work / "original.stdout").write_bytes(original.stdout)
    (work / "original.stderr").write_bytes(original.stderr)
    require(original.returncode == 0, "original Neuron reference failed")
    expected, position = [], 0
    while position < len(original.stdout):
        require(position+8 <= len(original.stdout), "truncated Neuron reference length")
        size = struct.unpack_from("<Q", original.stdout, position)[0]
        position += 8
        require(position+size <= len(original.stdout), "truncated Neuron reference reply")
        expected.append(original.stdout[position:position+size])
        position += size
    require(len(expected) == len(corpus), "Neuron reference case inventory differs")
    probe = Probe(library, symbol)
    projections = active = 0
    for index, (frame, reply) in enumerate(zip(corpus, expected, strict=True)):
        width = struct.unpack_from("<Q", frame, 8)[0]
        capacity, workspace = 40+width*40, 32+width*56
        require(len(reply) == capacity, "original Neuron result shape differs")
        projections += int(struct.unpack_from("<Q", reply, 16)[0] > 0)
        active += int(struct.unpack_from("<Q", reply, 24)[0] > 0)
        for extra, fill in ((0, 0xA5), (31, 0x5A)):
            try:
                probe.call(frame, reply, len(reply), capacity+extra, workspace+extra, workspace, fill)
            except Exception as error:
                raise RuntimeError(f"Neuron raw case {index} failed") from error
            report["native_calls"] += 1
    report["original_cases"] = len(corpus)
    report["cases_with_projection"] = projections
    report["cases_with_activation"] = active
    require(projections > 0 and active > 0, "Neuron numerical corpus missed active projections")
    report["widths"] = sorted({struct.unpack_from("<Q", frame, 8)[0] for frame in corpus})
    report["maximum_edges"] = max(struct.unpack_from("<Q", frame, 24)[0] for frame in corpus)
    require(report["widths"][0] == 5 and report["widths"][-1] == 256
            and report["maximum_edges"] == 4096, "Neuron boundary coverage incomplete")
    for frame in (corpus[0], corpus[-1], request(256, 51)):
        width = struct.unpack_from("<Q", frame, 8)[0]
        capacity, workspace = 40+width*40, 32+width*56
        for output_size, work_size in ((0, workspace), (39, workspace), (capacity-1, workspace),
                                      (capacity, 0), (capacity, 31), (capacity, workspace-1)):
            probe.call(frame, None, SHORT, output_size, work_size, 0)
            report["native_calls"] += 1
    malformed = list(malformed_cases())
    for index, frame in enumerate(malformed):
        for capacity, workspace in ((0, 0), (400, 400)):
            try:
                probe.call(frame, None, INVALID, capacity, workspace, 0)
            except Exception as error:
                raise RuntimeError(f"Neuron malformed case {index} failed") from error
            report["native_calls"] += 1
    report["malformed_cases"] = len(malformed)
    def parallel(index):
        frame, reply = corpus[index*17], expected[index*17]
        width = struct.unpack_from("<Q", frame, 8)[0]
        probe.call(frame, reply, len(reply), 40+width*40, 32+width*56, 32+width*56)
    with ThreadPoolExecutor(max_workers=8) as pool:
        parallel_results = list(pool.map(parallel, range(32)))
    require(len(parallel_results) == 32, "parallel Neuron calls incomplete")
    report["native_calls"] += 32
    report["concurrent_calls"] = 32
    inputs = {**bound, **original_inputs}
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "original Neuron source, generated harness or executable changed")
    return inputs


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "Neuron ABI report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.neuron-sparse-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "consumer_cases": 0, "failed": 0, "skipped": 0, "whole_product_qualified": False,
              "scope": "Complete pure sparse successor including recurrent state, inhibition, stable top-k, activity, thresholds, eligibility, projection metrics and prediction error. Full typed comparison includes the original config/frontier precedence and exact checkpoint/receipt identities. Persistence and the complete product remain separately qualified."}
    try:
        source = ROOT / "hia/neuron_sparse.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_neuron_sparse.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["neuron_sparse"]
            require(component["source_sha256"] == sha(source), "Neuron source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "Neuron library differs from build")
            symbol = "codex_hia_neuron_sparse"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            directory = library.parent
            report["development_scope"] = "Isolated proof without complete locked build admission."
        archive = directory / "libcodex_hia_neuron_sparse.a"
        bound = {str(path): sha(path) for path in (source, library, archive, Path(__file__).resolve())}
        report["source_and_library"] = bound
        original_inputs = run_raw(work, library, symbol, report)
        from neuron_sparse_consumer_oracle import compare_consumers
        consumer_inputs = compare_consumers(work / "consumers", directory, report)
        require(all(all(sha(path) == digest for path, digest in inputs.items())
                    for inputs in (bound, original_inputs, consumer_inputs)),
                "Neuron reference, current source, harness, dependency or native artifact changed")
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
