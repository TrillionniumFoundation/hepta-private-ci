#!/usr/bin/env python3
"""Both actual HIA ABI exports versus exact frozen f713 Rust canonical bytes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

from intuition_encoding_cases import ONE, U32, U64, records, unpack_case, word
from intuition_encoding_oracle import run_originals
from intuition_request_admission_dependencies import command, identity, track, write_json
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = U32, U32 - 1


class CompactTranscript:
    """Retain each call identity without exceeding the original file limit.

    Probe still executes all original byte/canary/immutability assertions.
    Full request and expected bytes remain in the admitted binary corpus.
    """

    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        row = json.loads(text)
        for field in ("request_hex", "workspace_hex", "output_hex"):
            raw = bytes.fromhex(row.pop(field))
            row[field.removesuffix("_hex")] = {
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")

    def flush(self):
        self.stream.flush()


def id_size(source, offset):
    return 4 + word(source, offset)


def disposition_size(source, tag_at, id_at):
    return 1 + id_size(source, id_at) if word(source, tag_at) == 10001 else 2


def payload_size(source, complete_size):
    """Only partition a captured original preimage; never encode field values."""
    operation = word(source, 8)
    if operation in (0, 1, 2, 6, 7):
        return complete_size
    if operation == 3:
        return (len(b"hepta.intuition.calibrated-decision.v1") + id_size(source, 32)
                + 7 * 32 + 3 * 8 + 2 * 4 + 1 + disposition_size(source, 216, 232) + 4)
    if operation == 4:
        return sum(id_size(source, at) + 8 for at in range(32, len(source), 144))
    if operation == 5:
        return 16
    if operation == 8:
        return (len(b"hepta.intuition.production-decision.v1\0") + 3 * 32 + 2
                + disposition_size(source, 144, 160))
    raise ValueError("unrecognized complete original transport")


def reply(source, payload):
    operation, total, cursor = (word(source, at) for at in (8, 16, 24))
    next_cursor = cursor + (len(source) - 32) // 144 if operation == 4 else cursor
    return struct.pack("<8Q", 1, operation, len(source), len(payload), total, cursor, next_cursor, 0) + source + payload


def changed_word(source, offset, value):
    changed = bytearray(source)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


def malformed_frames(representatives):
    for operation, (source, _payload) in sorted(representatives.items()):
        for offset, value in ((0, 0), (0, 2), (8, 9), (8, U64), (16, U32 + 1),
                              (16, U64), (24, word(source, 16) + 1)):
            yield f"op{operation}/header-{offset}-{value}", changed_word(source, offset, value)
        for size in (0, 1, 31, len(source) - 1, len(source) + 1):
            yield f"op{operation}/size-{size}", source[:size] + bytes(max(0, size - len(source)))
        yield f"op{operation}/oversize", source + bytes(147489 - len(source))
        id_offsets = {0: [32], 1: [32], 2: [32], 3: [32], 4: [32]}.get(operation, [])
        for offset in id_offsets:
            for length in (0, 129, U64):
                yield f"op{operation}/id-length-{length}", changed_word(source, offset, length)
            for value in (0, 32, 0xFF):
                changed = bytearray(source)
                changed[offset + 8] = value
                yield f"op{operation}/id-character-{value}", bytes(changed)
            length = word(source, offset)
            if length < 128:
                changed = bytearray(source)
                changed[offset + 8 + length] = 1
                yield f"op{operation}/id-padding", bytes(changed)
        if operation in (0, 1, 2):
            for count in (0, 129):
                yield f"op{operation}/candidate-count-{count}", changed_word(source, 16, count)
        bad = {
            0: [(168, 2), (176, 2), (192, ONE + 1), (200, ONE + 1), (208, ONE + 1)],
            2: [(184, ONE + 1), (192, U32 + 1), (200, U32 + 1), (208, 1000),
                (208, 1004), (216, U32 + 1), (224, U32 + 1), (256, U32 + 1),
                (288, ONE + 1), (296, U32 + 1), (304, 2000), (304, 2003), (328, 1)],
            3: [(184, ONE + 1), (192, U32 + 1), (200, U32 + 1), (208, 1000),
                (208, 1004), (216, 10000), (216, 10004)],
            4: [(168, ONE + 1)],
            5: [(32, ONE + 1), (40, ONE + 1)],
            6: [(16, 1)], 7: [(16, 1), (128, 2)],
            8: [(128, 1000), (128, 1004), (136, 13000), (136, 13004), (144, 10000), (144, 10004)],
        }.get(operation, [])
        for offset, value in bad:
            yield f"op{operation}/field-{offset}-{value}", changed_word(source, offset, value)
        if operation in (3, 8):
            tag_at, reason_at, id_at, low, high = (216, 224, 232, 11001, 11004) if operation == 3 else (144, 152, 160, 14001, 14005)
            zero_id = bytearray(source)
            zero_id[id_at:id_at + 136] = bytes(136)
            for tag, reasons in ((10002, (low - 1, high + 1)), (10003, (12000, 12003))):
                base = changed_word(bytes(zero_id), tag_at, tag)
                for reason in reasons:
                    yield f"op{operation}/reason-{tag}-{reason}", changed_word(base, reason_at, reason)
            if word(source, tag_at) == 10001:
                yield f"op{operation}/selected-unused-reason", changed_word(source, reason_at, 1)
        if operation == 2 and word(source, 304) == 2001:
            for offset in (312, 320):
                yield f"op2/deterministic-unused-{offset}", changed_word(source, offset, 1)
            changed = bytearray(source)
            changed[976] = 1
            yield "op2/deterministic-unused-stream", bytes(changed)


def native_worker(args):
    report = dict(schema="codex.hia.intuition-encoding-native-entry.v1", passed=False,
                  symbol=args.symbol, attempted={}, verified={}, skipped=0, retries=0)
    transcript = args.worker_report.with_suffix(".jsonl")
    probe, failure = None, None
    started = time.monotonic()
    try:
        representatives, concurrent_cases, kinds = {}, [], Counter()
        with transcript.open("x") as stream:
            probe = Probe(args.library, args.symbol, CompactTranscript(stream))
            count, frames_seen = 0, 0
            for case, original in zip(records(args.bound_input), records(args.expected_output), strict=True):
                frames, _ = unpack_case(case)
                digest, preimage, cursor = original[:32], original[32:], 0
                if hashlib.sha256(preimage).digest() != digest:
                    raise ValueError("original answer digest no longer matches its preimage")
                verified_parts = []
                for index, source in enumerate(frames):
                    size = payload_size(source, len(preimage))
                    payload = preimage[cursor:cursor + size]
                    if len(payload) != size:
                        raise ValueError("original preimage partition ended early")
                    cursor += size
                    body = reply(source, payload)
                    probe.call(source, len(body), body, f"original/{count}/{index}", capacity=len(body), workspace=b"")
                    verified_parts.append(payload)
                    operation = word(source, 8)
                    kinds[operation] += 1
                    representatives.setdefault(operation, (source, payload))
                    if len(concurrent_cases) < 32 and len(source) < 2000:
                        concurrent_cases.append((source, body))
                    frames_seen += 1
                if cursor != len(preimage) or hashlib.sha256(b"".join(verified_parts)).digest() != digest:
                    raise ValueError("complete original/native stream digest differs")
                count += 1
            if set(representatives) != set(range(9)):
                raise ValueError("not every native operation was exercised")
            for operation, (source, payload) in sorted(representatives.items()):
                body = reply(source, payload)
                capacities = sorted({*range(min(len(body), 128)), len(body) - 1})
                for capacity in capacities:
                    probe.call(source, SHORT, None, f"capacity/op{operation}/{capacity}", capacity=capacity)
                for capacity in (len(body) + 1, len(body) + 129):
                    probe.call(source, len(body), body, f"capacity/op{operation}/{capacity}", capacity=capacity)
                probe.call(source, INVALID, None, f"workspace/op{operation}", capacity=len(body), workspace=b"\0")
                probe.call(source, INVALID, None, f"capacity/oversize-op{operation}", capacity=1048577)
            malformed_count = 0
            for label, source in malformed_frames(representatives):
                for capacity in (0, min(1048576, len(source) * 2 + 1024)):
                    probe.call(source, INVALID, None, "malformed/" + label + f"/{capacity}", capacity=capacity)
                malformed_count += 1
            # Full u32 total/cursor transport uses one actual original item.
            # This is boundary admission, not allocation of 2^32-1 items.
            source, payload = representatives[4]
            source = source[:176]
            payload = payload[:id_size(source, 32) + 8]
            for total, cursor in ((U32, U32 - 1), (U32, U32)):
                current = changed_word(changed_word(source, 16, total), 24, cursor)
                body = reply(current, payload)
                if cursor < total:
                    probe.call(current, len(body), body, "u32/final-item", capacity=len(body))
                else:
                    probe.call(current, INVALID, None, "u32/past-final-item", capacity=len(body))
            source, payload = representatives[5]
            source = changed_word(changed_word(source, 16, U32), 24, U32)
            body = reply(source, payload)
            probe.call(source, len(body), body, "u32/final-tail", capacity=len(body))

            def concurrent(index):
                source, body = concurrent_cases[index * 7 % len(concurrent_cases)]
                probe.call(source, len(body), body, f"concurrent/{index}", capacity=len(body))

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
            stream.flush()
        report.update(passed=True, original_cases=count, original_frame_calls=frames_seen,
                      operations=dict(kinds), malformed_frames=malformed_count,
                      maximum_complete_propensity_list_executed=65536,
                      full_u32_coordinates_checked=True, full_u32_list_allocated=False)
    except BaseException as error:
        failure = error
        report.update(error=f"{type(error).__name__}: {error}")
    finally:
        if probe is not None:
            report.update(attempted=dict(probe.counts), verified=dict(probe.verified))
            if report["attempted"] != report["verified"]:
                report["passed"] = False
        if transcript.exists():
            report["transcript"] = identity(transcript)
        report["elapsed_seconds"] = time.monotonic() - started
        write_json(args.worker_report, report)
    if failure is not None:
        raise failure
    if not report["passed"]:
        raise RuntimeError("native calls were not all verified")


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia, directory = HERE.parent, args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    if "intuition_encoding" not in json.loads((directory / "build.json").read_bytes())["modules"]:
        raise ValueError("current build does not include the exact encoding module")
    contract_path = hia / "intuition_encoding.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    kernel = track(report, hia / "intuition_encoding.hepta")
    if (contract["schema"] != "codex.hia.intuition-encoding-buffer-contract.v1"
            or kernel["sha256"] != contract["source_sha256"] or kernel["bytes"] != contract["source_bytes"]):
        raise ValueError("current HIA source or buffer contract differs")
    paths = [Path(__file__), contract_path, HERE / "intuition_encoding_cases.py",
             HERE / "intuition_encoding_oracle.py", HERE / "intuition_encoding_dependencies.py",
             HERE / "intuition_encoding_oracle_driver.rs.txt", HERE / "intuition_request_admission_oracle.py",
             HERE / "intuition_request_admission_dependencies.py", HERE / "intuition_request_admission_cases.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_oracle.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths.extend(sorted((hia.parent / "codex-rs/hepta-intuition/src").glob("*.rs")))
    paths.extend(hia.parent / name for name in (
        "codex-rs/utils/hia-native/src/intuition_encoding.rs", "codex-rs/utils/hia-native/build.rs",
        "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/Cargo.toml",
        "codex-rs/hepta-intuition/Cargo.toml", "hia/joint_module_roles.json", "hia/toolchain.json"))
    for path in paths:
        track(report, path)
    bound, expected = run_originals(work, args.rustc, report)
    report["native_symbols"] = []
    for filename, symbol in (("intuition_encoding.so", "f0"),
                             ("libcodex_hia_intuition_encoding.so", "codex_hia_intuition_encoding")):
        library = directory / filename
        track(report, library)
        result = work / (symbol + ".json")
        try:
            command([sys.executable, "-B", Path(__file__), "--native-worker", "--library", library,
                     "--symbol", symbol, "--bound-input", bound, "--expected-output", expected,
                     "--worker-report", result], work, "native-" + symbol, report, group="native")
        finally:
            if result.exists():
                track(report, result)
                report["native_symbols"].append(json.loads(result.read_bytes()))
        if not report["native_symbols"][-1]["passed"]:
            raise ValueError("native ABI entry failed")
    if len(report["native_symbols"]) != 2 or len(report["native_commands"]) != 2:
        raise ValueError("actual native export/process count differs")
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-worker", action="store_true")
    parser.add_argument("--library", type=Path)
    parser.add_argument("--symbol")
    parser.add_argument("--bound-input", type=Path)
    parser.add_argument("--expected-output", type=Path)
    parser.add_argument("--worker-report", type=Path)
    parser.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.native_worker:
        if any(value is None for value in (args.library, args.symbol, args.bound_input, args.expected_output, args.worker_report)):
            parser.error("native worker requires its explicit library, symbol and original files")
        native_worker(args)
        return
    if args.report is None or args.rustc is None or args.library_dir is None:
        parser.error("--library-dir, --rustc and --report are required")
    if args.report.exists() or args.report.with_suffix(".originals").exists():
        raise ValueError("new independent evidence paths are required")
    report = dict(schema="codex.hia.intuition-encoding-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  intuition_owner_migrated=False,
                  scope="Canonical candidate/request/receipt encoding only. Standard hashing, routing, RNG, authority and writers retain their existing implementations.")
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
            if not report["inputs_unchanged"]:
                raise ValueError("qualification input changed")
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.report, report)
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
