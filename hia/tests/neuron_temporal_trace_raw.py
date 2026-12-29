"""Raw temporal frames are witnessed by the complete original Rust owner."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from neuron_temporal_trace_cases import cases
from neuron_temporal_trace_codec import read_results
from neuron_temporal_trace_execution import identity
from test_automation_interval_math_abi import Probe

INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2
H = 134_217_728


def original_results(rows, output, report):
    records = iter(read_results(output, len(rows)))
    raw_cases = []
    families, errors = Counter(), Counter()
    widths, intervals = set(), set()
    transitions = 0
    for scenario_id, row in enumerate(rows):
        for step_id, _ in enumerate(row["ticks"]):
            record = next(records)
            assert (record["scenario"], record["step"]) == (scenario_id, step_id)
            assert record["before"] == record["after"]
            families[row["family"]] += 1
            transitions += 1
            if record["status"] == 0:
                errors[record["error"]] += 1
                assert not record["request"] and not record["reply"]
                continue
            request, reply = record["request"], record["reply"]
            header = struct.unpack_from("<8Q", request)
            assert header[0] == 1 and header[1] in (0, 1)
            width, tau, dt = header[2:5]
            assert 1 <= width <= 256 and 1 <= tau <= 86_400_000_000
            assert (dt != 0) == bool(header[1]) and header[5:] == (0, 0, 0)
            assert len(request) == 64 + 24 * width
            assert len(reply) == 64 + 32 * width
            assert reply[:40] == request[:40] and reply[56:64] == b"\0" * 8
            assert reply[64:64 + 24 * width] == request[64:]
            widths.add(width)
            intervals.add(dt)
            raw_cases.append((f"original/{scenario_id}/{step_id}/{row['label']}",
                              request, reply))
    assert next(records, None) is None
    assert len(rows) == 3205 and transitions == 5621
    assert widths == set(range(1, 257))
    assert {0, 1, (1 << 63) - 1, 1 << 63, (1 << 64) - 1} <= intervals
    assert errors and raw_cases
    report.update(
        original_cases=len(rows), original_transitions=transitions,
        original_family_counts=dict(families), original_error_counts=dict(errors),
        direct_original_witnesses=len(raw_cases), complete_input_bytes_unchanged=True,
        full_widths=sorted(widths), observed_intervals=sorted(intervals),
        direct_expected_values="Only complete actual original-Rust request/reply witnesses; no Python numerical oracle.",
    )
    return raw_cases


def changed(raw, word, value):
    offset = word * 8
    return raw[:offset] + struct.pack("<Q", value & ((1 << 64) - 1)) + raw[offset + 8:]


def malformed(raw):
    version, has_previous, width, _, _, _, _, _ = struct.unpack_from("<8Q", raw)
    assert version == 1 and has_previous in (0, 1)
    for index, values in (
        (0, (0, 2, (1 << 64) - 1)),
        (1, (2, (1 << 64) - 1)),
        (2, (0, 257, (1 << 64) - 1)),
        (3, (0, 86_400_000_001, (1 << 64) - 1)),
        (4, (0,) if has_previous else (1, (1 << 64) - 1)),
        (5, (1,)), (6, (1,)), (7, (1,)),
    ):
        for value in values:
            yield f"header/{index}/{value}", changed(raw, index, value)
    for axis in range(3):
        for index in sorted({0, width - 1}):
            for value in (H + 1, -H - 1, (1 << 63) - 1, -(1 << 63)):
                yield f"component/{axis}/{index}/{value}", changed(
                    raw, 8 + axis * width + index, value)
    if not has_previous:
        for index in sorted({0, width - 1}):
            yield f"first-old/{index}", changed(raw, 8 + index, 1)
    for size in (1, 7, 8, 31):
        yield f"trailing/{size}", raw + b"T" * size


def execute_symbol(library, symbol, output, report_path, expected_sha):
    report = {"schema": "codex.hia.neuron-temporal-trace-symbol.v1",
              "passed": False, "library": identity(library), "symbol": symbol,
              "attempted": {}, "verified": {}, "input": identity(output)}
    assert report["library"]["sha256"] == expected_sha
    started = time.monotonic()
    transcript = report_path.with_suffix(".jsonl")
    failure = None
    probe = None
    try:
        rows = cases()
        raw_cases = original_results(rows, output, report)
        with transcript.open("x", encoding="utf-8") as log:
            probe = Probe(library, symbol, log)
            for label, raw, reply in raw_cases:
                probe.call(raw, len(reply), reply, label, capacity=len(reply))
            selected = {}
            for label, raw, reply in raw_cases:
                has_previous = struct.unpack_from("<Q", raw, 8)[0]
                if has_previous not in selected or len(reply) > len(selected[has_previous][1]):
                    selected[has_previous] = (raw, reply)
            assert set(selected) == {0, 1}
            for previous, (raw, reply) in sorted(selected.items()):
                assert len(raw) == 6208 and len(reply) == 8256
                needed = len(reply)
                for capacity in range(needed):
                    probe.call(raw, SHORT, None, f"capacity/{previous}/{capacity}",
                               capacity=capacity)
                for capacity in (needed + 1, needed + 17, needed + 129):
                    probe.call(raw, needed, reply, f"tail/{previous}/{capacity}",
                               capacity=capacity)
                for label, broken in malformed(raw):
                    for capacity in (0, needed - 1, needed, needed + 17):
                        probe.call(broken, INVALID, None,
                                   f"malformed/{previous}/{label}/{capacity}",
                                   capacity=capacity)
                for size in range(len(raw)):
                    probe.call(raw[:size], INVALID, None,
                               f"truncated/{previous}/{size}", capacity=needed)
                # The actual contract does not read or write workspace. Every
                # valid call must retain that behavior for nonempty workspace.
                for size in (1, 8, 33):
                    for capacity in (0, needed - 1, needed, needed + 17):
                        expected = SHORT if capacity < needed else needed
                        body = None if capacity < needed else reply
                        probe.call(raw, expected, body,
                                   f"workspace/{previous}/{size}/{capacity}",
                                   capacity=capacity, workspace=b"W" * size)

            def concurrent(index):
                label, raw, reply = raw_cases[index * 71 % len(raw_cases)]
                probe.call(raw, len(reply), reply, f"concurrent/{index}/{label}",
                           capacity=len(reply))

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
            log.flush()
        report["passed"] = True
    except BaseException as error:
        failure = error
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        if probe is not None:
            report["attempted"] = dict(probe.counts)
            report["verified"] = dict(probe.verified)
        if transcript.exists():
            report["transcript"] = identity(transcript)
        try:
            assert identity(library) == report["library"]
            assert identity(output) == report["input"]
            assert report["attempted"] == report["verified"]
        except BaseException as error:
            report["passed"] = False
            report["recheck_error"] = f"{type(error).__name__}: {error}"
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--symbol", required=True, choices=("f0", "codex_hia_neuron_temporal_trace"))
    parser.add_argument("--original-output", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    execute_symbol(args.library, args.symbol, args.original_output,
                   args.report, args.library_sha256)


if __name__ == "__main__":
    main()
