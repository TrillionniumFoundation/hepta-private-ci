#!/usr/bin/env python3
"""Compare both calibrated distribution entries with the unchanged original Rust output function."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from intuition_distribution_cases import (CORPUS, INPUTS, GOLDENS, ONE, OUTPUT_BYTES, OUTPUT_SHA256,
                                          RAW_BYTES, RAW_SHA256, cases, malformed_sources)
from intuition_distribution_oracle import MANIFEST, compile_originals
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


def decode_originals(raw, sources):
    offset = 0
    results = []
    for source in sources:
        count = struct.unpack_from("<Q", source, 16)[0]
        assert offset + 8 <= len(raw)
        length = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        assert length == 24 + 144 * count and offset + length <= len(raw)
        body = raw[offset:offset + length]
        observed_count, abstain, slow = struct.unpack_from("<3Q", body)
        assert observed_count == count and abstain <= ONE and slow in (0, ONE)
        probabilities = []
        for index in range(count):
            row = body[24 + 144 * index:24 + 144 * (index + 1)]
            original = source[192 + 144 * index:192 + 144 * (index + 1)]
            length, probability = struct.unpack_from("<2Q", row)
            assert row[:8] == original[:8] and row[16:] == original[16:]
            assert 1 <= length <= 128 and probability <= ONE
            probabilities.append(probability)
        results.append((tuple(probabilities), abstain, slow))
        offset += len(body)
    assert offset == len(raw)
    return results


def reply(source, result):
    schema, mode, count, tag = struct.unpack_from("<4Q", source)
    probabilities, abstain, slow = result
    assert schema == 1 and len(probabilities) == count
    return (struct.pack("<8Q", 1, mode, tag, count, abstain, slow, len(source), count * 8)
            + source + struct.pack(f"<{count}Q", *probabilities) + bytes(16))


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "intuition_distribution" in build["modules"]
    contract_path = hia / "intuition_distribution.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.intuition-distribution-buffer-contract.v1"
    kernel = track(report, hia / "intuition_distribution.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["header_bytes"] == 192
    assert contract["request"]["candidate_bytes"] == 144
    assert contract["request"]["maximum_candidates"] == 128
    assert contract["reply"]["header_bytes"] == 64 and contract["reply"]["maximum_bytes"] == 19728
    assert contract["workspace"]["minimum_bytes"] == 0 and contract["workspace"]["accepts_any_length"]
    qualification_inputs(hia.parent, contract, report)
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "intuition_distribution_cases.py",
             HERE / "intuition_distribution_oracle.py", MANIFEST, CORPUS, INPUTS,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["files"]]
    paths += [hia.parent / manifest["unchanged_type_prefix_source"]["path"]]
    for path in paths:
        track(report, path)
    labelled = cases()
    frames = [value.source() for _, value in labelled]
    assert len(frames) == 3501 and len(set(frames)) == len(frames)
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(frame)) + frame for frame in frames))
    report["original_input"] = track(report, input_path)
    assert report["original_input"]["bytes"] == RAW_BYTES
    assert report["original_input"]["sha256"] == RAW_SHA256
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == OUTPUT_BYTES
        assert hashlib.sha256(answers[name]).hexdigest() == OUTPUT_SHA256, "reconstructed original differs from retained original output"
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    results = decode_originals(answers["checked"], frames)
    for index, golden in GOLDENS.items():
        result = results[index]
        assert result == (tuple(golden["probabilities"]), golden["abstain"], golden["slow"]), index
    expected = [reply(source, result) for source, result in zip(frames, results)]
    case_manifest = work / "original-cases.json"
    case_manifest.write_text(json.dumps([
        {"index": index, "label": label, "candidate_count": len(case.rows),
         "mode": case.mode, "disposition_tag": case.tag,
         "source_sha256": hashlib.sha256(frame).hexdigest(),
         "original_probabilities": result[0], "original_abstain": result[1], "original_slow": result[2]}
        for index, ((label, case), frame, result) in enumerate(zip(labelled, frames, results))
    ], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report["original_cases_manifest"] = track(report, case_manifest)
    representatives = {}
    for source, result, body in zip(frames, results, expected):
        representatives.setdefault((struct.unpack_from("<Q", source, 8)[0], struct.unpack_from("<Q", source, 24)[0]), (source, body))
    maximum_index = max(range(len(frames)), key=lambda index: len(frames[index]))
    representatives["maximum"] = (frames[maximum_index], expected[maximum_index])
    malformed = malformed_sources()
    assert len(malformed) == 562
    malformed_bytes = b"".join(struct.pack("<Q", len(frame)) + frame for _, frame in malformed)
    assert hashlib.sha256(malformed_bytes).hexdigest() == "476a2fbe7f8fe4c8becbab80d07283ecc8852938e2faa8f930ee83e95263d26c"
    report["malformed_corpus_version"] = "reconstructed-v2"
    report["malformed_sha256"] = hashlib.sha256(malformed_bytes).hexdigest()
    report["original_retained_output_matched"] = True
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_mode_tag_counts=dict(Counter(f"{case.mode}:{case.tag}" for _, case in labelled)),
                  original_candidate_counts=sorted({len(case.rows) for _, case in labelled}),
                  golden_cases=len(GOLDENS), malformed_frames=len(malformed),
                  maximum_source_bytes=max(map(len, frames)), maximum_reply_bytes=max(map(len, expected)),
                  native_symbols=[])
    for filename, symbol in [("intuition_distribution.so", "f0"),
                             ("libcodex_hia_intuition_distribution.so", "codex_hia_intuition_distribution")]:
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
                    for capacity in (0, 63, 19728, 19857):
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                source, body = representatives["maximum"]
                required = len(body)
                for length in (1, 8, 33, 4096):
                    workspace = b"W" * length
                    for capacity in (0, required - 1, required, required + 9):
                        code, result = (SHORT, None) if capacity < required else (required, body)
                        probe.call(source, code, result, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=workspace)
                    for capacity in (0, 19728):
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
    observed = sum(sum(entry["verified"].values()) for entry in report["native_symbols"])
    assert observed == 13644 and observed <= 13828
    report["native_original_budget"] = 13828
    report["passed"] = True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    report = {"schema": "codex.hia.intuition-distribution-abi.v2", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact 7c8e original output_distribution with complete StableId equality, original order, deterministic duplicate matches, CounterBased masses and slow-path dominance. Independent reconstructed v2 producer must reproduce both retained original output bytes. Framing negatives are a new v2 set. Public request validation, full receipts and owners require separate gates."}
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
