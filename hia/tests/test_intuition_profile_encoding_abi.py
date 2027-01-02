#!/usr/bin/env python3
"""Both actual HIA exports versus frozen e891 profile preimages and errors."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

from intuition_profile_encoding_cases import ONE, U32, U64, changed_word, records, word
from intuition_profile_encoding_oracle import original_answer, run_originals
from intuition_request_admission_dependencies import command, identity, track, write_json
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = U32, U32 - 1


class CompactTranscript:
    """Preserve every call identity; Probe retains its original byte assertions."""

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


def reply(source, payload):
    return struct.pack("<8Q", 1, word(source, 8), len(source), len(payload), 0, 0, 0, 0) + source + payload


def malformed_frames(representatives):
    for operation, (source, _payload) in sorted(representatives.items()):
        for offset, value in ((0, 0), (0, 2), (8, 2), (8, U64),
                              (16, 1), (16, U64), (24, 1), (24, U64)):
            yield f"op{operation}/header-{offset}-{value}", changed_word(source, offset, value)
        for size in (0, 1, 31, len(source) - 1, len(source) + 1, 617):
            if size != len(source):
                yield f"op{operation}/size-{size}", source[:size] + bytes(max(0, size - len(source)))
        yield f"op{operation}/oversize", source + bytes(1048577 - len(source))
        for length in (0, 129, U64):
            yield f"op{operation}/id-length-{length}", changed_word(source, 32, length)
        for value in (0, 32, 47, 0x80, 0xFF):
            changed = bytearray(source)
            changed[40] = value
            yield f"op{operation}/id-character-{value}", bytes(changed)
        length = word(source, 32)
        if length < 128:
            changed = bytearray(source)
            changed[40 + length] = 1
            yield f"op{operation}/id-padding", bytes(changed)
        for index in range(11):
            changed = bytearray(source)
            changed[168 + index * 32:200 + index * 32] = bytes(32)
            yield f"op{operation}/empty-digest-{index}", bytes(changed)
        yield f"op{operation}/generation-zero", changed_word(source, 520, 0)
        yield f"op{operation}/inverted-window", changed_word(changed_word(source, 528, U64), 536, 0)
        for offset, value in (
            (544, ONE + 1), (544, U64), (552, U32 + 1), (552, U64),
            (560, U32 + 1), (560, U64), (568, ONE + 1), (568, U64),
            (576, 0), (576, 1), (576, 2), (576, 13000), (576, 13004), (576, U64),
        ):
            yield f"op{operation}/field-{offset}-{value}", changed_word(source, offset, value)


def native_worker(args):
    report = dict(schema="codex.hia.intuition-profile-encoding-native-entry.v1", passed=False,
                  symbol=args.symbol, attempted={}, verified={}, skipped=0, retries=0)
    transcript = args.worker_report.with_suffix(".jsonl")
    probe, failure = None, None
    started = time.monotonic()
    try:
        representatives, maximum_cases, concurrent_cases = {}, {}, []
        kinds, errors = Counter(), Counter()
        with transcript.open("x") as stream:
            probe = Probe(args.library, args.symbol, CompactTranscript(stream))
            count, accepted, rejected = 0, 0, 0
            for source, original in zip(records(args.bound_input), records(args.expected_output), strict=True):
                outcome = original_answer(original)
                operation = word(source, 8)
                if outcome == "accepted":
                    payload = original[40:]
                    body = reply(source, payload)
                    probe.call(source, len(body), body, f"original/{count}", capacity=len(body), workspace=b"")
                    representatives.setdefault(operation, (source, payload))
                    previous = maximum_cases.get(operation)
                    if previous is None or len(body) > len(reply(*previous)):
                        maximum_cases[operation] = (source, payload)
                    if len(concurrent_cases) < 32:
                        concurrent_cases.append((source, body))
                    accepted += 1
                else:
                    probe.call(source, INVALID, None, f"original-error/{count}", capacity=2048, workspace=b"")
                    probe.call(source, INVALID, None, f"original-error-no-capacity/{count}", capacity=0, workspace=b"")
                    errors[outcome] += 1
                    rejected += 1
                kinds[operation] += 1
                count += 1
            if count != 904 or accepted != 768 or rejected != 136 or set(representatives) != {0, 1}:
                raise ValueError("complete native/original operation inventory differs")
            for operation, (source, payload) in sorted(representatives.items()):
                body = reply(source, payload)
                for capacity in sorted({*range(min(len(body), 128)), len(body) - 1}):
                    probe.call(source, SHORT, None, f"capacity/op{operation}/{capacity}", capacity=capacity)
                for capacity in (len(body) + 1, len(body) + 129):
                    probe.call(source, len(body), body, f"capacity/op{operation}/{capacity}", capacity=capacity)
                probe.call(source, INVALID, None, f"workspace/op{operation}", capacity=len(body), workspace=b"\0")
                probe.call(source, INVALID, None, f"capacity/oversize-op{operation}", capacity=1048577)
            for operation, (source, payload) in sorted(maximum_cases.items()):
                body = reply(source, payload)
                for capacity in (len(body) - 1, len(body), len(body) + 1, 1048576):
                    result = SHORT if capacity < len(body) else len(body)
                    expected = None if result == SHORT else body
                    probe.call(source, result, expected, f"maximum/op{operation}/{capacity}", capacity=capacity)
            malformed_count = 0
            for label, source in malformed_frames(representatives):
                for capacity in (0, 2048):
                    probe.call(source, INVALID, None, "malformed/" + label + f"/{capacity}", capacity=capacity)
                malformed_count += 1

            def concurrent(index):
                source, body = concurrent_cases[index * 7 % len(concurrent_cases)]
                probe.call(source, len(body), body, f"concurrent/{index}", capacity=len(body))

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
            stream.flush()
        report.update(passed=True, original_cases=count, original_accepted=accepted,
                      original_rejected=rejected, operations=dict(kinds), original_errors=dict(errors),
                      malformed_frames=malformed_count,
                      maximum_reply_bytes=max(len(reply(*pair)) for pair in maximum_cases.values()),
                      original_full_u32_ppm_exercised=True, original_full_u64_exercised=True,
                      probability_one_exercised=True, profile_hash_owned_by_standard_sha2=True)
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
    if "intuition_profile_encoding" not in json.loads((directory / "build.json").read_bytes())["modules"]:
        raise ValueError("current build does not include the exact profile module")
    contract_path = hia / "intuition_profile_encoding.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    kernel = track(report, hia / "intuition_profile_encoding.hepta")
    if (contract["schema"] != "codex.hia.intuition-profile-encoding-buffer-contract.v1"
            or kernel["sha256"] != contract["source_sha256"] or kernel["bytes"] != contract["source_bytes"]):
        raise ValueError("current profile HIA source or buffer contract differs")
    paths = [Path(__file__), contract_path, HERE / "intuition_profile_encoding_cases.py",
             HERE / "intuition_profile_encoding_oracle.py", HERE / "intuition_encoding_dependencies.py",
             HERE / "intuition_profile_encoding_oracle_driver.rs.txt", HERE / "intuition_request_admission_oracle.py",
             HERE / "intuition_request_admission_dependencies.py", HERE / "intuition_request_admission_cases.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_oracle.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths.extend(sorted((hia.parent / "codex-rs/hepta-intuition/src").glob("*.rs")))
    paths.extend(hia.parent / name for name in (
        "codex-rs/utils/hia-native/src/intuition_profile_encoding.rs", "codex-rs/utils/hia-native/build.rs",
        "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/Cargo.toml",
        "codex-rs/hepta-intuition/Cargo.toml", "hia/joint_module_roles.json", "hia/toolchain.json"))
    for path in paths:
        track(report, path)
    bound, expected = run_originals(work, args.rustc, report)
    report["native_symbols"] = []
    for filename, symbol in (
        ("intuition_profile_encoding.so", "f0"),
        ("libcodex_hia_intuition_profile_encoding.so", "codex_hia_intuition_profile_encoding"),
    ):
        library = directory / filename
        track(report, library)
        result = work / (symbol + ".json")
        try:
            # Keep allocator arenas within the fixed native address-space limit.
            # Preserve the eight-worker workload and every process limit.
            command([sys.executable, "-B", Path(__file__), "--native-worker", "--library", library,
                     "--symbol", symbol, "--bound-input", bound, "--expected-output", expected,
                     "--worker-report", result], work, "native-" + symbol, report, group="native",
                    environment={"MALLOC_ARENA_MAX": "1"})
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
    report = dict(schema="codex.hia.intuition-profile-encoding-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  intuition_owner_migrated=False,
                  scope="Canonical policy profile and qualification payload encoding only. "
                        "Original shape errors, standard hashing, authentication, RNG, scoring and writers retain their existing owners.")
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
