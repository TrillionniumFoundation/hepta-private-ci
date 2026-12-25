#!/usr/bin/env python3
"""Qualify all three staged Q12 entries against the unchanged Rust oracle."""
import argparse
import concurrent.futures
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import traceback

from memory_cell_q12_cases import corpus, i16bytes, words
from memory_cell_q12_original import ROOT, require, save, sha
from test_memory_cell_q12_abi import frozen_oracle, guarded, jwrite

INVALID = 0xFFFFFFFF
BIAS = 1 << 40
MAX_DOT = 512 * 4096 * 32768
PHASES = ("dot", "clip", "logits")


def call(fn, source, output, workspace, salt=0):
    sb, sp, sl = guarded(source, salt)
    ob, op, ol = guarded(output, salt + 1)
    wb, wp, wl = guarded(workspace, salt + 2)
    before_source = bytes(sb)
    code = fn(sp, len(source), op, len(output), wp, len(workspace))
    assert 0 <= code <= 0xFFFFFFFF, ("upper return bits", code)
    assert bytes(sb) == before_source, "source bytes or guards changed"
    for buf, lead, size in ((ob, ol, len(output)), (wb, wl, len(workspace))):
        assert bytes(buf[:lead]) == b"\xa7" * lead
        assert bytes(buf[lead + size:]) == b"\xa7" * 19
    after_o, after_w = bytes(ob[ol:ol + len(output)]), bytes(wb[wl:wl + len(workspace)])
    if code >= 0xFFFFFFFE:
        assert after_o == output and after_w == workspace, "rejection mutated a caller buffer"
    else:
        assert code == len(output), ("successful phase must fill the exact output", code, len(output))
    return code, after_o, after_w


def forward(functions, row, expected, salt=0):
    n, h, b = row["n"], row["h"], row["b"]
    weights, features = row["weights"], row["features"]
    first = n * h
    bias_end = (n + 1) * h
    original_features = i16bytes(features)
    code, hidden, after_features = call(functions["dot"], i16bytes(weights[:first]),
                                      b"\xb3" * (8 * (h + 1)), original_features, salt)
    assert after_features == original_features
    status, value, original_logits = expected
    if status:
        assert code == INVALID
        return struct.pack("<3I", 1, 0, 0), 1
    assert code == 8 * (h + 1)
    dots = [sum(features[row] * weights[row * h + column] for row in range(n)) for column in range(h)]
    assert hidden == words([BIAS + dot for dot in dots] + [0]), row["name"]
    code, clipped, empty = call(functions["clip"], i16bytes(weights[first:bias_end]), hidden, b"", salt + 3)
    assert code == len(hidden) and empty == b""
    expected_hidden = [max(-4096, min(4096, (dot + 4096 * weights[first + column] + 2048) // 4096))
                       for column, dot in enumerate(dots)] + [4096]
    assert clipped == words([value & 65535 for value in expected_hidden]), row["name"]
    code, logits, after_hidden = call(functions["logits"], i16bytes(weights[bias_end:]),
                                     b"\xb3" * (8 * b), clipped, salt + 6)
    assert code == 8 * b and after_hidden[:-8] == clipped[:-8]
    assert struct.unpack_from("<Q", after_hidden, h * 8)[0] == value
    assert struct.unpack("<" + "q" * b, logits) == original_logits, row["name"]
    return struct.pack("<3I", 0, value, b) + logits, 3


def boundary_cases(functions):
    cases = []
    base = next(row for row in corpus() if row["name"] == "boundary-base")
    n, h, b = base["n"], base["h"], base["b"]
    first, second = n * h, (n + 1) * h
    source = i16bytes(base["weights"][:first])
    features = i16bytes(base["features"])
    raw_hidden = b"\xb3" * (8 * (h + 1))
    _, hidden, _ = call(functions["dot"], source, raw_hidden, features)
    biases = i16bytes(base["weights"][first:second])
    _, clipped, _ = call(functions["clip"], biases, hidden, b"")
    tail = i16bytes(base["weights"][second:])
    raw_logits = b"\xb3" * (8 * b)

    def reject(phase, name, s, o, w):
        code, _, _ = call(functions[phase], s, o, w, len(cases))
        assert code == INVALID, (phase, name, code)
        cases.append({"phase": phase, "name": name, "sizes": [len(s), len(o), len(w)]})

    for cut in range(len(source)):
        reject("dot", "source-cut-" + str(cut), source[:cut], raw_hidden, features)
    for cut in range(len(raw_hidden)):
        reject("dot", "output-cut-" + str(cut), source, raw_hidden[:cut], features)
    for cut in range(len(features)):
        reject("dot", "features-cut-" + str(cut), source, raw_hidden, features[:cut])
    reject("dot", "source-extra", source + b"\0", raw_hidden, features)
    reject("dot", "n-513", source, raw_hidden, b"\0" * 1026)
    reject("dot", "h-1025", source, b"\0" * 8208, features)
    for value in (-32768, -4097, 4097, 32767):
        reject("dot", "last-feature-" + str(value), source, raw_hidden,
               features[:-2] + struct.pack("<h", value))
    for cut in range(len(biases)):
        reject("clip", "bias-cut-" + str(cut), biases[:cut], hidden, b"")
    for cut in range(len(hidden)):
        reject("clip", "output-cut-" + str(cut), biases, hidden[:cut], b"")
    reject("clip", "workspace-nonempty", biases, hidden, b"\0")
    for value in (0, BIAS - MAX_DOT - 1, BIAS + MAX_DOT + 1, 2**64 - 1):
        changed = bytearray(hidden)
        struct.pack_into("<Q", changed, (h - 1) * 8, value)
        reject("clip", "last-accumulator-" + str(value), biases, changed, b"")
    for value in (1, 4096, 2**64 - 1):
        changed = bytearray(hidden)
        struct.pack_into("<Q", changed, h * 8, value)
        reject("clip", "phase-tail-" + str(value), biases, changed, b"")
    for cut in range(len(tail)):
        reject("logits", "source-cut-" + str(cut), tail[:cut], raw_logits, clipped)
    for cut in range(len(raw_logits)):
        reject("logits", "output-cut-" + str(cut), tail, raw_logits[:cut], clipped)
    for cut in range(len(clipped)):
        reject("logits", "hidden-cut-" + str(cut), tail, raw_logits, clipped[:cut])
    reject("logits", "bits-33", tail, b"\0" * 264, clipped)
    for value in (4097, 61439, 65536, 2**32, 2**64 - 1):
        changed = bytearray(clipped)
        struct.pack_into("<Q", changed, (h - 1) * 8, value)
        reject("logits", "last-hidden-" + str(value), tail, raw_logits, changed)
    for value in (0, 4095, 4097, 2**64 - 1):
        changed = bytearray(clipped)
        struct.pack_into("<Q", changed, h * 8, value)
        reject("logits", "phase-tail-" + str(value), tail, raw_logits, changed)
    # Exact reachable accumulator bounds and negative-half cases are accepted.
    accepted = []
    for accumulator in (BIAS - MAX_DOT, BIAS + MAX_DOT, BIAS - 2049, BIAS - 2048, BIAS - 2047,
                        BIAS + 2047, BIAS + 2048, BIAS + 2049):
        for bias in (-32768, 0, 32767):
            code, output, workspace = call(functions["clip"], i16bytes([bias]), words([accumulator, 0]), b"")
            golden = max(-4096, min(4096, (accumulator - BIAS + 4096 * bias + 2048) // 4096))
            assert code == 16 and output == words([golden & 65535, 4096]) and workspace == b""
            accepted.append({"accumulator": accumulator, "bias": bias, "hidden": golden})
    return cases, accepted, 2 + len(cases) + len(accepted)


def run(args):
    report_path = args.report.resolve()
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.memory-cell-q12-staged-abi.v1", "passed": False,
              "failed": 0, "skipped": 0, "whole_product_qualified": False,
              "scope": "All staged entries, original 151-case Rust end-to-end oracle, decomposed integer states and boundary mutation checks. Typed consumer tests remain separate."}
    try:
        require(__debug__, "assertions are mandatory")
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve()
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
        build = json.loads((directory / "build.json").read_bytes())
        bound = {str(Path(__file__).resolve()): sha(Path(__file__).resolve()),
                 str(Path(__file__).with_name("test_memory_cell_q12_abi.py")): sha(Path(__file__).with_name("test_memory_cell_q12_abi.py")),
                 str(Path(__file__).with_name("memory_cell_q12_cases.py")): sha(Path(__file__).with_name("memory_cell_q12_cases.py"))}
        handles, functions = [], {}
        for phase in PHASES:
            name = "memory_cell_q12_" + phase
            source, library, archive = ROOT / ("hia/" + name + ".hepta"), directory / ("libcodex_hia_" + name + ".so"), directory / ("libcodex_hia_" + name + ".a")
            component = build["modules"][name]
            require(component["source_sha256"] == sha(source), "staged source differs")
            require(component["codex_link_abi"]["library_sha256"] == sha(library), "staged library differs")
            require(component["codex_link_abi"]["archive_sha256"] == sha(archive), "staged archive differs")
            for path in (source, library, archive): bound[str(path)] = sha(path)
            handle = ctypes.CDLL(str(library)); handles.append(handle)
            fn = getattr(handle, "codex_hia_" + name)
            fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
            fn.restype = ctypes.c_uint64
            functions[phase] = fn
        rows = corpus()
        expected, oracle, original_inputs = frozen_oracle(rows, work, report)
        actual = bytearray(); calls = 0
        for index, (row, result) in enumerate(zip(rows, expected)):
            payload, count = forward(functions, row, result, index)
            actual.extend(payload); calls += count
        require(bytes(actual) == (work / "oracle-output.bin").read_bytes(), "staged outputs differ from original Rust")
        save(work / "native-output.bin", actual)
        boundary, accepted, count = boundary_cases(functions); calls += count
        jwrite(work / "boundary-cases.json", boundary)
        jwrite(work / "accepted-clip-boundaries.json", accepted)
        valid = [(r, e) for r, e in zip(rows[20:], expected[20:]) if e[0] == 0]
        def concurrent_case(index):
            row, result = valid[index % len(valid)]
            payload, count = forward(functions, row, result, index)
            return hashlib.sha256(payload).hexdigest(), count
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            concurrent_outputs = list(pool.map(concurrent_case, range(256)))
        calls += sum(count for _, count in concurrent_outputs)
        require(len(rows) == 151 and len(concurrent_outputs) == 256, "original/concurrent inventory changed")
        require(all(sha(path) == want for path, want in {**bound, **original_inputs}.items()), "test/source/native/oracle changed")
        require(recheck_inputs(report), "locked producer inputs changed")
        report.update(passed=True, original_cases=len(rows), original_oracle=oracle, native_calls=calls,
                      rejected_boundary_cases=len(boundary), accepted_clip_boundaries=len(accepted),
                      concurrent_cases=len(concurrent_outputs), source_and_libraries=bound,
                      native_output_sha256=hashlib.sha256(actual).hexdigest(),
                      source_and_features_unchanged=True, hidden_prefix_unchanged=True,
                      rejected_calls_leave_both_mutable_buffers_unchanged=True,
                      capacity_limit=1048576, maximum_hidden_bytes=8200,
                      historical_single_call_gate_unchanged=True)
    except Exception:
        report["failed"] = 1
        report["error"] = traceback.format_exc()
    jwrite(report_path, report)
    print(json.dumps({"passed": report["passed"], "native_calls": report.get("native_calls", 0)}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(not args.report.exists(), "staged report already exists")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    if args.worker:
        raise SystemExit(run(args))
    command = [sys.executable, "-B", str(Path(__file__).resolve()), *sys.argv[1:], "--worker"]
    with args.report.with_suffix(".worker.stdout").open("xb") as stdout, args.report.with_suffix(".worker.stderr").open("xb") as stderr:
        try:
            worker = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=300)
            code = worker.returncode
        except subprocess.TimeoutExpired:
            code = 124
    report = json.loads(args.report.read_bytes()) if args.report.exists() else {"passed": False, "failed": 1, "skipped": 0}
    report["protected_worker"] = {"returncode": code, "timeout_seconds": 300}
    if code != 0:
        report.update(passed=False, failed=max(1, report.get("failed", 0)))
    replacement = args.report.with_suffix(".report-new")
    jwrite(replacement, report)
    os.replace(replacement, args.report)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)
