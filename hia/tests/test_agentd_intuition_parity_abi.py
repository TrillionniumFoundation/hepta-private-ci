#!/usr/bin/env python3
"""Formal current-lock parity ABI gate against the real typed Rust closure/trace."""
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

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires enabled Python assertions")

import agentd_intuition_parity_oracle as original
import agentd_intuition_parity_wire as wire
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = (ctypes.c_ubyte * (33 + len(data) + 49))()
        ctypes.memset(self.raw, 0xA5, len(self.raw))
        if data:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, data, len(data))
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = bytes(self.raw)

    def verify(self, expected):
        assert bytes(self.raw) == self.before[:33] + expected + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, code, expected, label, capacity, workspace=b""):
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        record = {"label": label, "source_bytes": len(raw), "source_sha256": digest(raw),
                  "workspace_bytes": len(workspace), "capacity": capacity, "expected_code": code,
                  "passed": False}
        try:
            actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                                   work.pointer, len(workspace))
            body = bytes(output.raw)[33:33 + capacity]
            record.update(code=actual, output_sha256=digest(body))
            assert actual == code, record
            source.verify(raw)
            work.verify(workspace)
            output.verify(output.data if expected is None else expected + output.data[len(expected):])
            record["passed"] = True
            return body[:len(expected)] if expected is not None else None
        except BaseException as error:
            record["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            with self.lock:
                self.stream.write(json.dumps(record, sort_keys=True) + "\n")
                self.counts[label.split("/")[0]] += 1

    def chain(self, case, answer, chunks, label):
        plan = wire.trace_plan(case, answer, chunks)
        actual_state, observed_visits, final = None, [], None
        for index, (raw, expected) in enumerate(plan):
            operation = struct.unpack_from("<Q", raw, 8)[0]
            if operation:
                assert actual_state is not None and raw[64:320] == actual_state
            body = self.call(raw, len(expected), expected, f"{label}/{index}", len(expected) + 17)
            values = struct.unpack_from("<8Q", body)
            consumed, processed = values[3:5]
            observed_visits.extend(range(processed - consumed, processed))
            actual_state, final = body[64:320], values
        assert observed_visits == answer["visited"]
        assert (final[2] == 1) == answer["matched"]
        expected_first = answer["matching_positions"][0] + 1 if answer["matching_positions"] else 0
        assert final[5] == expected_first
        return plan


def invalid_and_capacity(probe, plan):
    valid_begin, valid_feed, valid_finish = (row[0] for row in plan)
    for label, source in wire.malformed_packets(valid_begin, valid_feed, valid_finish):
        for capacity in (0, 639, 640, 9873):
            probe.call(source, wire.INVALID, None, f"invalid/{label}/{capacity}", capacity)
    for packet, (raw, expected) in enumerate(plan):
        for capacity in range(len(expected)):
            probe.call(raw, wire.SHORT, None, f"short/{packet}/{capacity}", capacity)
        for capacity in (len(expected), len(expected) + 1, len(expected) + 17, len(expected) + 37):
            probe.call(raw, len(expected), expected, f"tail/{packet}/{capacity}", capacity)
        for size in (1, 8, 33):
            for capacity in (0, len(expected) - 1, len(expected) + 17):
                probe.call(raw, wire.INVALID, None, f"workspace/{packet}/{size}/{capacity}",
                           capacity, bytes([0x57]) * size)


def ignored_raw_fields(probe, case, answer):
    plan = wire.trace_plan(case, answer)
    raw, expected = plan[0]
    state = probe.call(raw, len(expected), expected, "raw-ignored/begin", len(expected) + 17)[64:320]
    raw, expected = plan[1]
    assert raw[64:320] == state
    if case["case_id"] == "abi-wrong-first-ignored-tail":
        raw = wire.replace_word(raw, 320 + 144, 0)
    elif case["case_id"] == "abi-duplicate-ignored-probability":
        raw = wire.replace_word(raw, 320 + 144 + 8, wire.U64)
        raw = wire.replace_word(raw, 320 + 2 * 144, 0)
    else:
        raw = wire.replace_word(raw, 328, wire.U64)
        raw = wire.replace_word(raw, 320 + 2 * 144 + 8, wire.U64)
    header = struct.unpack_from("<8Q", expected)
    expected = wire.reply(raw, header[6], header[3], header[4], header[5])
    body = probe.call(raw, len(expected), expected, "raw-ignored/feed", len(expected) + 17)
    if header[2] == 0:
        final_raw = wire.finish(body[64:320], header[4])
        final_expected = wire.reply(final_raw, 7, 0, header[4], header[5])
        probe.call(final_raw, len(final_expected), final_expected, "raw-ignored/finish",
                   len(final_expected) + 17)


def typed_rejections(binary, environment, cases, work, report):
    base = next(row for row in cases if row["case_id"] == "slice-1-one-0")
    variants = []
    for field, value in (("canonical_id", ""), ("canonical_id", "a" * 129),
                         ("canonical_id", "bad id"), ("authenticated_id", ""),
                         ("probability", wire.ONE + 1), ("canonical", 5), ("authenticated", 3)):
        changed = {**base, field: value}
        variants.append(changed)
    rows = base["rows"]
    variants.append({**base, "rows": [{**rows[0], "candidate_id": ""}]})
    variants.append({**base, "rows": [{**rows[0], "probability": wire.ONE + 1}]})
    for index, case in enumerate(variants):
        request = work / f"typed-invalid-{index}.jsonl"
        request.write_text(json.dumps(case) + "\n")
        code, output = original.command_record([str(binary)], ROOT, environment, work,
                                                f"typed-invalid-{index}", 60, report, request=request)
        assert code != 0 and output.read_bytes() == b"", "real typed constructor accepted invalid input"
    report["typed_constructor_rejections"] = len(variants)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    # Every library that may be loaded must already belong to native_inputs'
    # admitted current module inventory, before source capture can add keys.
    for path in (directory / "agentd_intuition_parity.so",
                 directory / "libcodex_hia_agentd_intuition_parity.so",
                 HERE.parent / "agentd_intuition_parity.hepta"):
        key = str(path.resolve(strict=True))
        if key not in report["inputs"]:
            raise RuntimeError(f"parity input is absent from native admission: {path}")
        original.capture(path, report, expected=report["inputs"][key])
    original.capture(Path(__file__), report)
    original.capture(HERE / "agentd_intuition_parity_wire.py", report)
    cases = wire.cases()
    binary, environment = original.compile_original(work, args.cargo, args.rustc, report)
    answers = original.run_original(binary, environment, cases, work, report)
    typed_rejections(binary, environment, cases, work, report)
    rows = list(zip(cases, answers))
    report.update(original_cases=len(rows), native_symbols=[], streams_per_symbol=0)
    sample = next(row for row in rows if row[0]["case_id"] == "slice-1-one-0")
    sample_plan = wire.trace_plan(*sample)
    assert len(sample_plan) == 3
    for filename, symbol in (("agentd_intuition_parity.so", "f0"),
                             ("libcodex_hia_agentd_intuition_parity.so",
                              "codex_hia_agentd_intuition_parity")):
        transcript = work / f"{symbol}.jsonl"
        item = {"filename": filename, "symbol": symbol, "transcript": str(transcript), "counts": {}}
        report["native_symbols"].append(item)
        probe, streams = None, 0
        try:
            with transcript.open("x") as stream:
                probe = Probe(directory / filename, symbol, stream)
                for case, answer in rows:
                    probe.chain(case, answer, (64,), f"typed/{case['case_id']}")
                    streams += 1
                    if case["case_id"].startswith("slice-") and len(case["rows"]) in (65, 129, 257):
                        for chunks in ((1,), (7, 64, 3), (63, 1, 64)):
                            probe.chain(case, answer, chunks, f"segmented/{case['case_id']}/{chunks}")
                            streams += 1
                invalid_and_capacity(probe, sample_plan)
                for case, answer in rows[:3]:
                    ignored_raw_fields(probe, case, answer)
                maximum = next(row for row in rows if row[0]["case_id"] == "slice-1025-missing")
                raw, expected = wire.trace_plan(*maximum)[1]
                assert len(raw) == 9536 and len(expected) == 9856
                for capacity in (0, 1, 319, 639, len(expected) - 1):
                    probe.call(raw, wire.SHORT, None, f"maximum-short/{capacity}", capacity)
                probe.call(raw, len(expected), expected, "maximum-tail", len(expected) + 37)

                def concurrent(index):
                    case, answer = rows[index * 37 % len(rows)]
                    probe.chain(case, answer, (1, 63, 64), f"concurrent/{index}")
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(64)))
                streams += 64
        finally:
            item["counts"] = dict(probe.counts) if probe is not None else {}
            item["complete_streams"] = streams
            if transcript.is_file():
                item["transcript_bytes"] = transcript.stat().st_size
                item["transcript_sha256"] = original.sha(transcript)
    report["streams_per_symbol"] = report["native_symbols"][0]["complete_streams"]
    assert report["streams_per_symbol"] == report["native_symbols"][1]["complete_streams"]
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--cargo", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    report = {"schema": "codex.hia.agentd-intuition-parity-abi.v1", "passed": False,
              "product_runtime_qualification": False, "actual_signed_host_owner_executed": False,
              "arbitrary_forged_state_authenticated": False,
              "proof_limit": "Exact admitted native symbols, original typed closure/trace and private sequential chains are checked. Structural checks do not prove arbitrary self-consistent forged success.",
              "skipped": 0, "retries": 0, "native_calls": 0}
    started = time.monotonic()
    try:
        run(args, report)
    except BaseException as error:
        report["passed"] = False
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["native_calls"] = sum(sum(row["counts"].values())
                                     for row in report.get("native_symbols", []))
        report["elapsed_seconds"] = time.monotonic() - started
        report["inputs_unchanged"] = bool(report.get("inputs")) and recheck_inputs(report)
        if not report["inputs_unchanged"]:
            report["passed"] = False
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        if not report["inputs_unchanged"] and sys.exc_info()[0] is None:
            raise RuntimeError("parity inputs changed before gate completion")
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
