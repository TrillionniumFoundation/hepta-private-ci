#!/usr/bin/env python3
"""Compare both assignment admission entries with the unchanged original Rust validator."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from intuition_assignment_cases import GOLDENS, U64, cases, malformed_sources
from intuition_assignment_oracle import MANIFEST, compile_originals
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


def qualification_inputs(root, contract, report):
    root = root.resolve(strict=True)
    rows = contract["qualification_inputs"]
    assert isinstance(rows, list) and rows, "missing qualification inputs"
    seen = set()
    admitted = []
    for expected in rows:
        relative = Path(expected["path"])
        assert (not relative.is_absolute() and relative.parts
                and ".." not in relative.parts
                and relative.as_posix() == expected["path"]), "invalid qualification input path"
        assert expected["path"] not in seen, "duplicate qualification input"
        seen.add(expected["path"])
        path = (root / relative).resolve(strict=True)
        assert path.is_relative_to(root), "qualification input outside source"
        actual = track(report, path)
        assert (actual["bytes"], actual["sha256"]) == (expected["bytes"], expected["sha256"]), expected["path"]
        if "git_blob" in expected:
            raw = path.read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            assert blob == expected["git_blob"], expected["path"]
        admitted.append({"path": expected["path"], "bytes": actual["bytes"],
                         "sha256": actual["sha256"]})
    report["qualification_inputs"] = admitted


def reply(source, result):
    schema, mode, count = struct.unpack_from("<3Q", source)
    status, index = result
    assert schema == 1 and status in (0, 1, 2, 3, 4)
    assert (mode == 0 and status == 0) or mode == 1
    assert (status == 3 and index < count) or (status != 3 and index == U64)
    return struct.pack("<8Q", 1, mode, status, count, index, len(source), 0, 0) + source + bytes(16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "intuition_assignment" in build["modules"]
    contract_path = hia / "intuition_assignment.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.intuition-assignment-buffer-contract.v1"
    kernel = track(report, hia / "intuition_assignment.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["header_bytes"] == 96
    assert contract["request"]["candidate_bytes"] == 16
    assert contract["request"]["maximum_candidates"] == 128
    assert contract["reply"]["header_bytes"] == 64 and contract["reply"]["maximum_bytes"] == 2224
    assert contract["workspace"]["minimum_bytes"] == 0 and contract["workspace"]["accepts_any_length"]
    qualification_inputs(hia.parent, contract, report)
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "intuition_assignment_cases.py",
             HERE / "intuition_assignment_oracle.py", MANIFEST,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["files"]]
    paths += [hia.parent / manifest["unchanged_type_prefix_source"]["path"]]
    for path in paths:
        track(report, path)
    labelled = cases()
    frames = [value.source() for _, value in labelled]
    assert len(frames) == 2412 and len(set(frames)) == len(frames)
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(frame)) + frame for frame in frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(frames) * 16
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    results = list(struct.iter_unpack("<2Q", answers["checked"]))
    assert {status for status, _ in results} == {0, 1, 2, 3, 4}
    for (label, _), result in zip(labelled, results):
        if label in GOLDENS:
            assert result == GOLDENS[label], (label, result, GOLDENS[label])
    expected = [reply(source, result) for source, result in zip(frames, results)]
    case_manifest = work / "original-cases.json"
    case_manifest.write_text(json.dumps([
        {"index": index, "label": label, "candidate_count": len(case.rows), "mode": case.mode,
         "draw": case.draw, "source_sha256": hashlib.sha256(frame).hexdigest(),
         "original_status": result[0], "original_index": result[1]}
        for index, ((label, case), frame, result) in enumerate(zip(labelled, frames, results))
    ], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report["original_cases_manifest"] = track(report, case_manifest)
    representatives = {}
    for source, result, body in zip(frames, results, expected):
        representatives.setdefault((struct.unpack_from("<Q", source, 8)[0], result[0]), (source, body))
    maximum_index = max(range(len(frames)), key=lambda index: len(frames[index]))
    representatives["maximum"] = (frames[maximum_index], expected[maximum_index])
    malformed = malformed_sources()
    assert len(malformed) == 351
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_status_counts=dict(Counter(status for status, _ in results)),
                  original_candidate_counts=sorted({len(case.rows) for _, case in labelled}),
                  original_error_indices=sorted({index for status, index in results if status == 3}),
                  golden_cases=len(GOLDENS), malformed_frames=len(malformed),
                  maximum_source_bytes=max(map(len, frames)), maximum_reply_bytes=max(map(len, expected)),
                  native_symbols=[])
    for filename, symbol in [("intuition_assignment.so", "f0"),
                             ("libcodex_hia_intuition_assignment.so", "codex_hia_intuition_assignment")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (source, body) in enumerate(zip(frames, expected)):
                    probe.call(source, len(body), body, f"oracle/{index}", capacity=len(body))
                for tag, (source, body) in representatives.items():
                    required = len(body)
                    short_capacities = (range(required) if required <= 256 else
                        sorted(set(range(0, required, 32)) | {1, 63, 64, 79, 80, required - 1}))
                    for capacity in short_capacities:
                        probe.call(source, SHORT, None, f"capacity/{tag}-{capacity}", capacity=capacity)
                    for capacity in (required + 1, required + 8, required + 129):
                        probe.call(source, required, body, f"capacity/{tag}-{capacity}", capacity=capacity)
                for label, source in malformed:
                    for capacity in (0, 63, 2224, 2353):
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                source, body = representatives["maximum"]
                required = len(body)
                for length in (1, 8, 33, 4096):
                    workspace = b"W" * length
                    for capacity in (0, required - 1, required, required + 9):
                        code, result = (SHORT, None) if capacity < required else (required, body)
                        probe.call(source, code, result, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=workspace)
                    for capacity in (0, 2224):
                        probe.call(malformed[0][1], INVALID, None,
                                   f"workspace-malformed/{length}-{capacity}",
                                   capacity=capacity, workspace=workspace)
                for capacity in (0, required):
                    code, result = (SHORT, None) if capacity < required else (required, body)
                    probe.call(source, code, result, f"workspace/profile-maximum-{capacity}",
                               capacity=capacity, workspace=b"M" * 1_048_576)

                def concurrent(index):
                    chosen = (index * 71) % len(frames)
                    probe.call(frames[chosen], len(expected[chosen]), expected[chosen],
                               f"concurrent/{index}", capacity=len(expected[chosen]))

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
    report = {"schema": "codex.hia.intuition-assignment-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact cc314 original validate_assignment with original u128 checked_add and real FixedQ32, ProbabilityQ32, BoundedText, StableId and Digest32 methods. Checked/optimized Rust preserve stream/draw/first candidate/total error order. Raw ONE draw and non-normalized probabilities are canonical domain-error inputs; malformed framing is separate. Public request validation, risk routing, full receipts and actual owners require separate gates."}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(p["verified"].values()) for p in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(p["attempted"].values()) for p in report.get("native_symbols", []))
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
