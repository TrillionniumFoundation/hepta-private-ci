#!/usr/bin/env python3
"""Compare full original owner sets with native streams and the actual planner."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path

from control_owner_set_digest_cases import LENGTH_VALUES, cases
from control_owner_set_digest_protocol import record, split_records
from control_owner_set_digest_raw import Evidence, Probe, accepted, boundaries
from control_owner_set_digest_repo import run, track

def execute(spec, work, report):
    original = report["owner_set_corpus"]
    corpus = spec["contract"]["corpus"]
    for key in ("case_count", "owner_occurrences", "maximum_owner_count",
                "maximum_id_bytes", "owners_input_bytes", "owners_input_sha256",
                "length_projection_values", "length_projection_input_sha256"):
        assert original[key] == corpus[key], key
    rows = cases()
    digests = split_records(spec["expected"].read_bytes())
    length_rows = split_records(
        Path(report["original_profiles"]["checked"]["actual_length_projection"]["path"]).read_bytes())
    assert len(rows) == len(digests) == 833 and all(len(x) == 32 for x in digests)
    assert len(length_rows) == len(LENGTH_VALUES) and all(len(x) == 4 for x in length_rows)
    owner_occurrences = sum(len(row.owners) for row in rows)
    stream_frames = owner_occurrences + 2 * len(rows)
    report.update(whole_object_cases=len(rows), typed_cases=len(rows),
                  raw_frame_cases=stream_frames, owner_occurrences=owner_occurrences,
                  scalar_length_projections=len(LENGTH_VALUES),
                  length_projection_is_not_huge_object_execution=True,
                  original_rust_oracle_executed=True,
                  complete_original_result_bytes=spec["expected"].stat().st_size,
                  complete_original_result_sha256=hashlib.sha256(spec["expected"].read_bytes()).hexdigest(),
                  corpus=corpus)
    evidence = Evidence(work)
    exports = []
    def flow(probe, case, digest, label, fill=0x5A, group="original-whole-owner-set"):
        workspace, processed, count = accepted(
            probe, 0, len(case.owners), 0, 0, bytes([fill]) * 640, b"",
            label + "-begin", group=group)
        for index, owner in enumerate(case.owners):
            workspace, processed, count = accepted(
                probe, 1, len(case.owners), processed, count, workspace, owner,
                label + "-owner-" + str(index), group=group)
        accepted(probe, 2, len(case.owners), processed, count, workspace, b"",
                 label + "-finish", digest, group)
    try:
        for library in spec["libraries"]:
            probe = Probe(library, evidence)
            for index, (case, digest) in enumerate(zip(rows, digests)):
                flow(probe, case, digest, case.label, (0, 0x5A, 0xFF)[index % 3])
            for value, expected in zip(LENGTH_VALUES, length_rows):
                workspace, _, _ = accepted(
                    probe, 0, value, 0, 0, bytes([0x3C]) * 640, b"",
                    "original-usize-prefix-" + str(value), group="original-usize-prefix")
                assert workspace[99:103] == expected
            # The reviewed ABI boundary fixtures remain separate from original
            # whole-result expectations. Their tiny A/B setup uses standard
            # hashlib solely to check the completed boundary fixture stream.
            boundaries(probe)
            def concurrent(index):
                chosen = (index * 7) % 133
                flow(probe, rows[chosen], digests[chosen], "concurrent-" + str(index),
                     index, "concurrent-original")
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(concurrent, range(32)))
            exports.append(dict(symbol=library["symbol"], passed=True,
                                complete_original_lists=len(rows),
                                complete_original_stream_frames=stream_frames,
                                original_scalar_projections=len(LENGTH_VALUES)))
    finally:
        report["native_calls"] = dict(evidence.counts)
        report["native_call_total"] = sum(evidence.counts.values())
        report["verified_native_calls"] = evidence.verified
        evidence.close()
        for filename in ("native-buffers.zlib.bin", "native-calls.jsonl"):
            path = work / filename
            if path.is_file():
                track(report, path)
    assert report["verified_native_calls"] == report["native_call_total"]
    report["native_exports"] = exports
    report["raw_abi_passed"] = True
    report["original_scope"] = (
        "All 833 complete expected digests come from both executions of the unchanged "
        "original private planner function and real full types. Original ordering, "
        "duplicates, all ID widths, empty sets, and 16384-owner streams are retained. "
        "Fifteen full-usize prefix observations are scalar projections only. "
        "Both actual native exports execute every complete original stream. "
        "The separate ABI boundary setup uses standard hashlib for one tiny fixture; "
        "it never supplies the original whole-object expected stream. "
        "Malformed/short/over-capacity calls preserve every buffer and red zone. "
        "Typed caller and actual-output corruption checks are separate required steps.")
    assert spec["expected"].read_bytes() == b"".join(record(x) for x in digests)
    return rows, digests

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--require-sha2-custody", action="store_true")
    run(parser.parse_args(), execute)

if __name__ == "__main__":
    main()
