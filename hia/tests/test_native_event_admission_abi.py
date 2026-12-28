#!/usr/bin/env python3
"""Compare both native event admission ABI entries with the frozen original Rust prefix."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from native_event_admission_cases import Case, cases, malformed_sources, raw_supplements
from native_event_admission_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def reply(source, status):
    assert len(source) == 296 and status in range(4)
    return struct.pack("<QQ", 1, status) + source + bytes(16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "native_event_admission" in build["modules"]
    contract_path = hia / "native_event_admission.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.native-event-admission-buffer-contract.v1"
    kernel = track(report, hia / "native_event_admission.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 296 and contract["reply"]["bytes"] == 328
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "native_event_admission_cases.py",
             HERE / "native_event_admission_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["blocks"].values()]
    paths.extend(hia.parent / manifest[key]["path"] for key in ("derived_validator", "derived_types"))
    for path in paths:
        track(report, path)
    labelled = cases()
    values = [value for _, value in labelled]
    assert len(values) == 7657
    assert len({value.original_input() for value in values}) == len(values)
    frames = [value.source() for value in values]
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(value.original_input() for value in values))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(values) * 8
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    statuses = [value[0] for value in struct.iter_unpack("<Q", answers["checked"])]
    assert set(statuses) == set(range(4))
    expected = [reply(source, status) for source, status in zip(frames, statuses)]
    valid_frame = Case().source()
    valid_body = expected[frames.index(valid_frame)]
    assert valid_body == reply(valid_frame, 0)
    supplementary = raw_supplements()
    report.update(original_cases=len(values), original_status_counts=dict(Counter(statuses)),
                  original_profiles_equal=True, supplemental_numeric_cases=len(supplementary),
                  supplemental_scope="Full-width raw oversize lengths, ignored padding and absent metadata; not allocated as original Rust strings.",
                  native_symbols=[])
    for filename, symbol in [("native_event_admission.so", "f0"),
                             ("libcodex_hia_native_event_admission.so", "codex_hia_native_event_admission")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (source, body) in enumerate(zip(frames, expected)):
                    probe.call(source, 328, body, f"oracle/{index}", capacity=328)
                for label, source, status in supplementary:
                    probe.call(source, 328, reply(source, status), f"numeric/{label}", capacity=328)
                for capacity in range(328):
                    probe.call(valid_frame, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [329, 336, 425]:
                    probe.call(valid_frame, 328, valid_body, f"capacity/{capacity}", capacity=capacity)
                for label, source in malformed_sources() + [(f"short-source-{n}", valid_frame[:n]) for n in range(296)] + [(f"long-source-{n}", valid_frame + bytes(n)) for n in (1, 32, 296)]:
                    for capacity in [0, 327, 328, 425]:
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, 327, 328, 425]:
                        probe.call(valid_frame, INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=b"W" * length)

                def concurrent(index):
                    chosen = (index * 71) % len(frames)
                    probe.call(frames[chosen], 328, expected[chosen], f"concurrent/{index}", capacity=328)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"]
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.native-event-admission-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Five original NativeJournal event admission prefixes, types and helpers on full UTF-8 strings, all 2880 event/state/presence/rejection combinations, and ordered error cases. No writer, record, replay-file or daemon-activation result is claimed by this pure ABI gate."}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(p["verified"].values()) for p in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(p["attempted"].values())
                                                for p in report.get("native_symbols", []))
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
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"],
                      "native_calls": report["native_calls"]}, sort_keys=True))


if __name__ == "__main__":
    main()
