#!/usr/bin/env python3
"""Compare both bounded recursive-utility ABI entries with frozen Rust arithmetic."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import json
from pathlib import Path
from pathlib import PurePosixPath
import struct
import threading
import time
import traceback

from automation_interval_math_oracle import command, identity
from ndu_recursive_cases import CASE_COUNT, CORPUS_SHA256, EXPECTED_NATIVE_COUNTS, cases, frame, malformed
from ndu_recursive_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Guard
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def track(report, path):
    path = Path(path).resolve(strict=True)
    actual = identity(path)
    report["inputs"][str(path)] = actual["sha256"]
    return actual


def reply(source, projection_count, values):
    n = (len(source) - 64) // 16
    assert len(source) == 64 + 16 * n and len(values) == 8 * (n + 1)
    return struct.pack("<6Q", 1, 0, n, projection_count, len(values), len(source)) + source + values + bytes(16)


def decode_answers(raw, inputs):
    result = []
    at = 0
    for value in inputs:
        n, projected = struct.unpack_from("<2Q", raw, at)
        assert n == len(value["events"]) and projected <= n
        at += 16
        values = raw[at:at + 8 * (n + 1)]
        assert len(values) == 8 * (n + 1)
        decoded = struct.unpack(f"<{n + 1}q", values)
        assert decoded[-1] == value["terminal"]
        assert all(value["lower"] <= number <= value["upper"] for number in decoded)
        result.append(reply(frame(value), projected, values))
        if value["label"] == "original-gv001":
            assert (decoded, projected) == ((5_755_256_177, 4_509_715_661, 1 << 32), 0)
        at += len(values)
    assert at == len(raw), "partial or trailing original numerical output"
    return result


class Probe:
    def __init__(self, library, symbol, output):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.output = output
        self.lock = threading.Lock()
        self.counts = Counter()
        self.verified = Counter()

    def record(self, value):
        with self.lock:
            self.output.write(json.dumps(value, sort_keys=True) + "\n")
            self.output.flush()

    def call(self, raw, expected_code, body, label, capacity, workspace):
        source = Guard(raw)
        output = Guard(bytes([0x6D]) * capacity)
        work = Guard(workspace)
        category = label.split("/", 1)[0]
        with self.lock:
            self.counts[category] += 1
        self.record({"phase": "attempt", "symbol": self.symbol, "label": label,
                     "source_length": len(raw), "output_capacity": capacity,
                     "workspace_capacity": len(workspace), "expected_code": expected_code,
                     "expected_reply_hex": body.hex() if body is not None else None,
                     "source_before_hex": source.before.hex(), "output_before_hex": output.before.hex(),
                     "workspace_before_hex": work.before.hex()})
        code = self.function(source.pointer, len(raw), output.pointer, capacity,
                             work.pointer, len(workspace))
        self.record({"phase": "return", "symbol": self.symbol, "label": label, "actual_code": code,
                     "source_after_hex": bytes(source.raw).hex(),
                     "output_after_hex": bytes(output.raw).hex(),
                     "workspace_after_hex": bytes(work.raw).hex()})
        assert code == expected_code, (label, code, expected_code)
        source.verify(raw)
        if body is None:
            output.verify(output.data)
            work.verify(workspace)
        else:
            assert code == len(body) <= capacity
            output.verify(body + output.data[len(body):])
            values = body[48 + len(raw):-16]
            required = 24 + len(values)
            assert len(workspace) >= required
            actual_work = bytes(work.raw)[33:33 + len(workspace)]
            work.verify(actual_work[:24] + values + workspace[required:])
        with self.lock:
            self.verified[category] += 1
        self.record({"phase": "verified", "symbol": self.symbol, "label": label})


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    hia = HERE.parent
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "ndu_recursive" in build["modules"]
    contract_path = hia / "ndu_recursive.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.ndu-recursive-buffer-contract.v1"
    kernel = track(report, hia / "ndu_recursive.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["header_bytes"] == 64 and contract["request"]["maximum_bytes"] == 8256
    assert contract["reply"]["header_bytes"] == 48 and contract["reply"]["maximum_bytes"] == 12424
    assert contract["workspace"]["minimum_formula"] == "24 + 8 * (n + 1)"
    assert contract["workspace"]["maximum_used_bytes"] == 4128
    assert contract["borrowed_buffer_capacity"] == 1048576
    report["buffer_contract"] = contract
    qualification = contract["qualification_inputs"]
    assert isinstance(qualification, list) and qualification
    seen = set()
    for row in qualification:
        name = row["path"]
        assert isinstance(name, str) and name and "\\" not in name and ":" not in name
        relative = PurePosixPath(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        assert relative.as_posix() == name and name not in seen
        seen.add(name)
        path = (ROOT / relative).resolve(strict=True)
        assert path.is_relative_to(ROOT.resolve())
        assert type(row["bytes"]) is int and row["bytes"] >= 0
        actual = track(report, path)
        assert (actual["bytes"], actual["sha256"]) == (row["bytes"], row["sha256"])
        if "git_blob" in row:
            assert actual["git_blob"] == row["git_blob"]
        report.setdefault("qualification_inputs", []).append({"source_relative": name, **actual})
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "ndu_recursive_cases.py", HERE / "ndu_recursive_oracle.py",
             MANIFEST, contract_path, HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py"]
    paths.extend(ROOT / row["path"] for row in manifest["files"].values())
    paths.extend(ROOT / row["path"] for row in manifest["blocks"].values())
    for path in paths:
        track(report, path)
    rows = cases()
    frames = [frame(value) for value in rows]
    assert len(frames) == len(set(frames)) == CASE_COUNT
    assert hashlib.sha256(b"".join(frames)).hexdigest() == CORPUS_SHA256
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for mode, binary in binaries.items():
        output = command([binary], work, f"execute-{mode}", report, stdin_path=input_path)
        answers[mode] = output.read_bytes()
        report.setdefault("original_outputs", {})[mode] = track(report, output)
    assert answers["checked"] == answers["optimized"], "original overflow profiles diverge"
    bodies = decode_answers(answers["checked"], rows)
    report.update(original_cases=len(rows), original_profiles_equal=True,
                  original_status_counts={"0": len(rows)}, arithmetic_failure_examples=0,
                  arithmetic_failure_scope="No fabricated failure: canonical discounts <= 1, i128 sum, then i64-bounded projection.",
                  numerical_comparison_only=True, full_typed_receipt_test_executed=False,
                  native_symbols=[])
    boundary = [0, next(i for i, row in enumerate(rows) if row["label"] == "canonical-last-event-512")]
    for filename, symbol in (("ndu_recursive.so", "f0"),
                             ("libcodex_hia_ndu_recursive.so", "codex_hia_ndu_recursive")):
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl.gz"
        entry = {"filename": filename, "symbol": symbol, "transcript_path": str(transcript),
                 "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with gzip.open(transcript, "xt", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (row, raw, body) in enumerate(zip(rows, frames, bodies, strict=True)):
                    required = 24 + 8 * (len(row["events"]) + 1)
                    probe.call(raw, len(body), body, f"oracle/{index}", len(body) + (index % 3) * 17,
                               bytes([0x57]) * (required + (index % 5) * 7))
                for index in boundary:
                    row, raw, body = rows[index], frames[index], bodies[index]
                    required = 24 + 8 * (len(row["events"]) + 1)
                    short_outputs = range(len(body)) if len(row["events"]) == 1 else (
                        0, 1, 47, 48, 63, 64, 135, 136, len(body) - 1)
                    for capacity in short_outputs:
                        probe.call(raw, SHORT, None, f"output-short/{index}-{capacity}", capacity,
                                   bytes([0x57]) * required)
                    short_work = range(required) if len(row["events"]) == 1 else (
                        0, 1, 23, 24, 31, 32, required - 1)
                    for length in short_work:
                        for capacity in (0, len(body) + 17):
                            probe.call(raw, SHORT, None, f"workspace-short/{index}-{length}-{capacity}",
                                       capacity, bytes([0x57]) * length)
                    for length in (required, required + 1, required + 129):
                        for capacity in (len(body), len(body) + 1, len(body) + 129):
                            probe.call(raw, len(body), body, f"tails/{index}-{length}-{capacity}",
                                       capacity, bytes([0x39]) * length)
                    for label, bad in malformed(row):
                        for capacity in (0, len(body) - 1, len(body), len(body) + 17):
                            for length in (0, required - 1, required, required + 29):
                                probe.call(bad, INVALID, None,
                                           f"malformed/{index}-{label}-{capacity}-{length}", capacity,
                                           bytes([0x57]) * length)
                    for replay in range(4):
                        probe.call(raw, len(body), body, f"replay/{index}-{replay}", len(body) + 33,
                                   bytes([17 + replay]) * (required + 65))

                def concurrent(index):
                    chosen = index * 71 % len(rows)
                    row, raw, body = rows[chosen], frames[chosen], bodies[chosen]
                    required = 24 + 8 * (len(row["events"]) + 1)
                    probe.call(raw, len(body), body, f"concurrent/{index}", len(body) + 31,
                               bytes([index % 256]) * (required + 13))

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified))
        entry["transcript"] = track(report, transcript)
        assert entry["attempted"] == entry["verified"] == EXPECTED_NATIVE_COUNTS
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    assert not args.report.is_relative_to(ROOT.resolve()), "keep all gate outputs outside source"
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.ndu-recursive-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Frozen Rust recurrence/multiply on canonical numeric paths. Full original evaluate is retained for actual product-type receipt tests; no fake Digest32 is used."}
    failure = None
    started = time.monotonic()
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}",
                      traceback=traceback.format_exc())
    finally:
        for entry in report.get("native_symbols", []):
            try:
                entry["transcript"] = track(report, entry["transcript_path"])
            except BaseException as error:
                report.update(passed=False, transcript_error=f"{type(error).__name__}: {error}")
                failure = failure or error
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(
            sum(row["attempted"].values()) for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "raw qualification input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}, sort_keys=True))


if __name__ == "__main__":
    main()
