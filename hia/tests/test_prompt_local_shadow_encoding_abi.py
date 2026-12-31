#!/usr/bin/env python3
"""Compare both native encoders with newly executed, unchanged Rust helpers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import identity
from prompt_local_shadow_encoding_cases import (
    ALPHABET, CAPACITY, DOMAINS, ROW_WIDTHS, U32, U64,
    cases, header, pack_blob, pack_case, payload_length, records, word, words,
)
from prompt_local_shadow_encoding_oracle import run_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = U32, U32 - 1
EXPECTED_CASES, EXPECTED_FRAMES = 1368, 7931
EXPECTED_BYTES = 34_439_120
EXPECTED_CORPUS_SHA = "c139a85e509abf298cbbd4b505704d285d00c027cb4135812cb51bde94bead6c"
EXPECTED_LABELS_SHA = "2e6f3ca620caa8b8aa5a1e577e4cd1cdcc4e6419b707198b33fb46e06da65cb5"


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def wire_reply(source, payload):
    op, total, cursor, count = (word(source, offset) for offset in (8, 16, 24, 32))
    assert cursor <= total and count <= total - cursor
    return words(1, op, len(source), len(payload), total, cursor, cursor + count, 0) + source + payload


def original_parts(case, answer):
    assert len(answer) >= 32
    preimage = answer[32:]
    assert hashlib.sha256(preimage).digest() == answer[:32]
    cursor, result = 0, []
    for source in case.frames:
        length = payload_length(source)
        payload = preimage[cursor:cursor + length]
        assert len(payload) == length
        result.append((source, wire_reply(source, payload)))
        cursor += length
    assert cursor == len(preimage), "original stream did not split into the declared complete frame inventory"
    return result


def patch_word(raw, offset, value):
    result = bytearray(raw)
    struct.pack_into("<Q", result, offset, value)
    return bytes(result)


def malformed(representatives):
    for op, (source, _) in sorted(representatives.items()):
        for size in sorted({*range(64), len(source) - 1, len(source) + 1}):
            value = source[:size] + bytes(max(0, size - len(source)))
            yield f"extent-{op}-{size}", value, b""
        for offset, values in ((0, (0, 2, U64)), (8, (9, U64)),
                               (32, (1025, U64)), (40, (U64,)),
                               (48, (1, U64)), (56, (1, U64))):
            for value in values:
                yield f"header-{op}-{offset}-{value}", patch_word(source, offset, value), b""
        yield f"cursor-{op}", patch_word(source, 24, U64), b""
        if op in ROW_WIDTHS:
            yield f"row-width-{op}", patch_word(source, 40, 0), b""
            yield f"row-count-{op}", patch_word(source, 32, 0), b""
            yield f"remaining-{op}", patch_word(source, 16, 0), b""
            invalid = patch_word(patch_word(source, 16, U64), 24, U64)
            yield f"cursor-overflow-{op}", invalid, b""
        else:
            yield f"fixed-count-{op}", patch_word(source, 32, 1), b""
            yield f"fixed-width-{op}", patch_word(source, 40, 1), b""
        offsets = {0: (72,), 1: (64, 200, 336), 3: (64, 200),
                   5: (72, 208), 6: (64, 312), 7: (64, 200)}.get(op, ())
        for offset in offsets:
            for length in (0, 129, U64):
                yield f"id-length-{op}-{offset}-{length}", patch_word(source, offset, length), b""
            for delta in (9, 135):
                raw = bytearray(source)
                raw[offset + delta] = 1
                yield f"id-padding-{op}-{offset}-{delta}", bytes(raw), b""
            for character in (0, 32, 47, 128, 255):
                raw = bytearray(source)
                raw[offset + 8] = character
                yield f"id-char-{op}-{offset}-{character}", bytes(raw), b""
        for offset in {0: (64,), 6: (448,)}.get(op, ()):
            for value in (U32 + 1, U64):
                yield f"u32-{op}-{value}", patch_word(source, offset, value), b""
        for offset in {1: (472, 480), 5: (64,)}.get(op, ()):
            for value in (2, U64):
                yield f"tag-{op}-{offset}-{value}", patch_word(source, offset, value), b""
        for length in (1, 8, 129):
            yield f"workspace-{op}-{length}", source, bytes([0x57]) * length
    source = representatives[0][0]
    for character in range(256):
        if character not in ALPHABET:
            raw = bytearray(source)
            raw[80] = character
            yield f"all-invalid-id-octets-{character}", bytes(raw), b""
    for size in (516_161, CAPACITY, CAPACITY + 1):
        yield f"oversized-source-{size}", source + bytes(size - len(source)), b""


def coordinate_boundaries(probe, representatives):
    calls = 0
    totals = (0, 1, U32 - 1, U32, U32 + 1, (1 << 63) - 1, 1 << 63, U64)
    for op in DOMAINS:
        original_source, original_body = representatives[op]
        original_payload = original_body[64 + len(original_source):]
        for total in totals:
            source = patch_word(original_source, 16, total)
            # Only the count suffix is projected here. These are explicitly
            # header arithmetic checks, not materialized billion-row streams.
            payload = original_payload[:-4] + min(total, U32).to_bytes(4, "big")
            body = wire_reply(source, payload)
            probe.call(source, len(body), body, f"coordinate/prefix-{op}-{total}", capacity=len(body) + 17)
            calls += 1
    for op, width in ROW_WIDTHS.items():
        original_source, original_body = representatives[op]
        assert word(original_source, 32) == 1
        payload = original_body[64 + len(original_source):]
        source = patch_word(patch_word(original_source, 16, U64), 24, U64 - 1)
        body = wire_reply(source, payload)
        probe.call(source, len(body), body, f"coordinate/last-u64-row-{op}", capacity=len(body) + 17)
        empty = header(op, U64, U64, 0, width)
        body = wire_reply(empty, b"")
        probe.call(empty, len(body), body, f"coordinate/empty-final-row-{op}", capacity=len(body) + 17)
        calls += 2
    source, body = representatives[8]
    payload = body[64 + len(source):]
    source = patch_word(patch_word(source, 16, U64), 24, U64)
    body = wire_reply(source, payload)
    probe.call(source, len(body), body, "coordinate/footer-u64", capacity=len(body) + 17)
    return calls + 1


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    library_dir = args.library_dir.resolve(strict=True)
    native_inputs(library_dir / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((library_dir / "build.json").read_bytes())
    assert "prompt_local_shadow_encoding" in build["modules"]
    contract_path = hia / "prompt_local_shadow_encoding.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.prompt-local-shadow-encoding-buffer-contract.v1"
    source = track(report, hia / "prompt_local_shadow_encoding.hepta")
    assert (source["bytes"], source["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert (contract["buffer_capacity"], contract["workspace_bytes"],
            contract["request"]["maximum_source_bytes"], contract["reply"]["maximum_reply_bytes"]) == (
                CAPACITY, 0, 516_160, 1_006_720)
    current_inputs = set()
    for binding in contract["qualification_inputs"]:
        relative = Path(binding["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        assert binding["path"] not in current_inputs
        current_inputs.add(binding["path"])
        path = hia.parent / relative
        assert path.resolve(strict=True).is_relative_to(hia.parent)
        actual = track(report, path)
        assert (actual["bytes"], actual["sha256"]) == (binding["bytes"], binding["sha256"])
        raw = path.read_bytes()
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == binding["git_blob"]
    assert {
        "hia/tests/test_prompt_local_shadow_encoding_abi.py",
        "hia/tests/prompt_local_shadow_encoding_oracle.py",
        "hia/prompt_local_shadow_encoding.hepta",
        "codex-rs/hepta-prompt-optimizer/src/local_shadow_digest.rs",
        "codex-rs/utils/hia-native/build.rs",
    } <= current_inputs
    report["qualification_inputs"] = contract["qualification_inputs"]
    for path in (Path(__file__), HERE / "prompt_local_shadow_encoding_cases.py",
                 HERE / "prompt_local_shadow_encoding_oracle.py",
                 HERE / "prompt_local_shadow_encoding_dependencies.py",
                 HERE / "prompt_local_shadow_encoding_oracle_driver.rs.txt", contract_path,
                 HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
                 HERE / "automation_interval_math_oracle.py", HERE / "test_network_host_abi.py"):
        track(report, path)
    for name in ("local_shadow_digest.rs", "local_shadow_encoding.rs", "local_shadow_encoding_transport.rs",
                 "local_shadow_encoding_inverse.rs", "local_shadow_encoding_tests.rs"):
        track(report, hia.parent / "codex-rs/hepta-prompt-optimizer/src" / name)
    track(report, hia.parent / "codex-rs/utils/hia-native/src/prompt_local_shadow_encoding.rs")
    input_path, answer_path = run_originals(work, args.rustc, report)
    assert input_path.stat().st_size == EXPECTED_BYTES
    assert track(report, input_path)["sha256"] == EXPECTED_CORPUS_SHA
    track(report, answer_path)
    report["native_symbols"] = []
    for filename, symbol in (("prompt_local_shadow_encoding.so", "f0"),
                             ("libcodex_hia_prompt_local_shadow_encoding.so", "codex_hia_prompt_local_shadow_encoding")):
        library = library_dir / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        labels, frames_seen, corpus = [], 0, hashlib.sha256()
        representatives, maximum_frames = {}, {}
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for case, answer in zip(cases(), records(answer_path), strict=True):
                    labels.append(case.label)
                    corpus.update(pack_blob(pack_case(case)))
                    for index, (source, body) in enumerate(original_parts(case, answer)):
                        op = word(source, 8)
                        probe.call(source, len(body), body, f"original/{case.label}/{index}", capacity=len(body) + 17)
                        frames_seen += 1
                        if op not in representatives and (op not in ROW_WIDTHS or word(source, 32) == 1):
                            representatives[op] = (source, body)
                        if op not in maximum_frames or len(body) > len(maximum_frames[op][1]):
                            maximum_frames[op] = (source, body)
                assert len(labels) == EXPECTED_CASES and frames_seen == EXPECTED_FRAMES
                assert corpus.hexdigest() == EXPECTED_CORPUS_SHA
                assert hashlib.sha256(json.dumps(labels, separators=(",", ":")).encode()).hexdigest() == EXPECTED_LABELS_SHA
                assert set(representatives) == set(range(9))
                assert max(len(frame) for frame, _ in maximum_frames.values()) == 516_160
                assert max(len(reply) for _, reply in maximum_frames.values()) == 1_006_720
                for op, (source, body) in sorted(representatives.items()):
                    for capacity in range(len(body)):
                        probe.call(source, SHORT, None, f"short/{op}/{capacity}", capacity=capacity)
                    for capacity in (len(body), len(body) + 1, len(body) + 33, CAPACITY):
                        probe.call(source, len(body), body, f"capacity/{op}/{capacity}", capacity=capacity)
                    probe.call(source, INVALID, None, f"oversized-output/{op}", capacity=CAPACITY + 1)
                for op, (source, body) in sorted(maximum_frames.items()):
                    for capacity in sorted({0, 63, len(body) - 1, len(body), min(CAPACITY, len(body) + 1)}):
                        valid = capacity >= len(body)
                        probe.call(source, len(body) if valid else SHORT, body if valid else None,
                                   f"maximum/{op}/{capacity}", capacity=capacity)
                malformed_count = 0
                for label, source, workspace in malformed(representatives):
                    malformed_count += 1
                    for capacity in (0, 1024):
                        probe.call(source, INVALID, None, f"invalid/{label}/{capacity}",
                                   capacity=capacity, workspace=workspace)
                coordinates = coordinate_boundaries(probe, representatives)
                def concurrent(index):
                    source, body = representatives[index % 9]
                    probe.call(source, len(body), body, f"concurrent/{index}", capacity=len(body) + 17)
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
                entry.update(original_streams=len(labels), original_frames=frames_seen,
                             malformed_frames=malformed_count, coordinate_boundary_calls=coordinates,
                             concurrent_calls=256, maximum_source_bytes=max(len(v[0]) for v in maximum_frames.values()),
                             maximum_reply_bytes=max(len(v[1]) for v in maximum_frames.values()))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"]
    report.update(passed=True, original_cases=EXPECTED_CASES, original_frames=EXPECTED_FRAMES,
                  complete_original_streams_verified=True, original_order_and_duplicates_preserved=True,
                  original_buffer_capacity_preserved=True, maximum_source_bytes=516_160,
                  maximum_reply_bytes=1_006_720,
                  header_boundary_scope="Full-u64 stream coordinates and count-prefix saturation checks; billion-row lists are not materialized or claimed.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.prompt-local-shadow-encoding-abi.v1", "passed": False,
              "inputs": {}, "native_calls": 0, "skipped": 0, "retries": 0,
              "original_rust_oracle_executed": False, "whole_owner_migrated": False,
              "whole_product_qualified": False, "historical_qualification_transferred": False}
    started, failure = time.monotonic(), None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values()) for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "raw ABI inputs changed"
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
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "original_frames", "native_calls")}))


if __name__ == "__main__":
    main()
