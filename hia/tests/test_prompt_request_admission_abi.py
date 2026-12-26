#!/usr/bin/env python3
"""Compare prompt request admission with the frozen real-Vec Rust validator."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from prompt_request_admission_cases import Case, cases, malformed_sources, raw_count_cases
from prompt_request_admission_oracle import MANIFEST, compile_originals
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


def reply(source, status):
    assert len(source) == 128 and status in range(6)
    return struct.pack("<6Q", 1, 1, status, 0, 0, 0) + source + bytes(16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "prompt_request_admission" in build["modules"]
    contract_path = hia / "prompt_request_admission.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.prompt-request-admission-buffer-contract.v1"
    kernel = track(report, hia / "prompt_request_admission.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 128 and contract["reply"]["bytes"] == 192
    qualification_inputs(hia.parent, contract, report)
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "prompt_request_admission_cases.py",
             HERE / "prompt_request_admission_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["files"].values()]
    paths += [hia.parent / manifest[key]["path"] for key in ("derived_original", "oracle_main")]
    paths += [hia.parent / row["path"] for row in manifest["typed_fixtures"]]
    for path in paths:
        track(report, path)
    labelled = cases()
    frames = [value.source() for _, value in labelled]
    assert len(frames) == 1355 and len(set(frames)) == len(frames)
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(frames) * 8
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    results = [row[0] for row in struct.iter_unpack("<Q", answers["checked"])]
    assert set(results) == set(range(6))
    case_manifest = work / "original-cases.json"
    case_manifest.write_text(json.dumps([
        {"index": index, "label": label, "candidate_count": case.candidate_count,
         "maximum_selected": case.maximum_selected, "budget": case.budget,
         "source_sha256": hashlib.sha256(frame).hexdigest(), "original_status": status}
        for index, ((label, case), frame, status) in enumerate(zip(labelled, frames, results))
    ], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report["original_cases_manifest"] = track(report, case_manifest)
    expected = [reply(source, answer) for source, answer in zip(frames, results)]
    representatives = {}
    for source, answer, body in zip(frames, results, expected):
        representatives.setdefault(answer, (source, body))
    assert len(representatives) == 6
    supplements = raw_count_cases()
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_status_counts=dict(Counter(results)),
                  original_vec_lengths=sorted({case.candidate_count for _, case in labelled}),
                  raw_count_supplements={"count": len(supplements),
                      "reference": "Original first branch count > 4096; no Vec of these lengths was constructed.",
                      "cases": [{"label": label, "count": case.candidate_count, "expected_status": status,
                                 "source_sha256": hashlib.sha256(case.source()).hexdigest()}
                                for label, case, status in supplements]},
                  native_symbols=[])
    for filename, symbol in [("prompt_request_admission.so", "f0"),
                             ("libcodex_hia_prompt_request_admission.so", "codex_hia_prompt_request_admission")]:
        library = directory / filename
        track(report, library)
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as output:
            probe = Probe(library, symbol, output)
            try:
                for index, (source, body) in enumerate(zip(frames, expected)):
                    probe.call(source, 192, body, f"oracle/{index}", capacity=192)
                for label, case, status in supplements:
                    source = case.source()
                    probe.call(source, 192, reply(source, status), label, capacity=192)
                for tag, (source, body) in representatives.items():
                    for capacity in range(192):
                        probe.call(source, SHORT, None, f"capacity/{tag}-{capacity}", capacity=capacity)
                    for capacity in (193, 200, 289):
                        probe.call(source, 192, body, f"capacity/{tag}-{capacity}", capacity=capacity)
                valid_frame = Case().source()
                malformed = malformed_sources()
                malformed += [(f"short-source-{n}", valid_frame[:n]) for n in range(128)]
                malformed += [(f"long-source-{n}", valid_frame + bytes(n)) for n in (1, 128)]
                for label, source in malformed:
                    for capacity in (0, 191, 192, 289):
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                source, body = representatives[0]
                for length in (0, 1, 8, 33, 4096):
                    for capacity in (0, 191, 192, 289):
                        code, result = (SHORT, None) if capacity < 192 else (192, body)
                        probe.call(source, code, result, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=b"W" * length)
                for capacity in (0, 192):
                    code, result = (SHORT, None) if capacity < 192 else (192, body)
                    probe.call(source, code, result, f"workspace/profile-maximum-{capacity}",
                               capacity=capacity, workspace=b"M" * 1_048_576)

                def concurrent(index):
                    chosen = (index * 71) % len(frames)
                    probe.call(frames[chosen], 192, expected[chosen], f"concurrent/{index}", capacity=192)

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
    report = {"schema": "codex.hia.prompt-request-admission-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Exact original validate_request in checked and optimized Rust, real Vec lengths bounded by 4097, complete usize/u64 selection/budget and all digest bits. Raw count supplements beyond this bounded corpus are separately labelled, never claimed as real Vec oracle executions. Sorting, graph admission, candidate scan, portfolio arithmetic, receipts and writers are not migrated by this module."}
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
