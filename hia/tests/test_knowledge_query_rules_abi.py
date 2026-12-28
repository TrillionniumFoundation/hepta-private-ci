#!/usr/bin/env python3
"""Compare both KG buffer entries with the frozen original Rust predicates."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from knowledge_query_rules_cases import Case, cases, malformed_sources
from knowledge_query_rules_oracle import MANIFEST, compile_originals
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
        assert type(expected) is dict and set(expected) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"}), "qualification input fields differ"
        assert type(expected["bytes"]) is int, "qualification byte count must be an integer"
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


def reply(source, answer):
    assert len(source) == 128 and len(answer) == 3
    operation = struct.unpack_from("<Q", source, 8)[0]
    return struct.pack("<6Q", 1, operation, *answer, 0) + source + bytes(16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert "knowledge_query_rules" in build["modules"]
    contract_path = hia / "knowledge_query_rules.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.knowledge-query-rules-buffer-contract.v1"
    kernel = track(report, hia / "knowledge_query_rules.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 128 and contract["reply"]["bytes"] == 192
    qualification_inputs(hia.parent, contract, report)
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "knowledge_query_rules_cases.py",
             HERE / "knowledge_query_rules_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py"]
    paths += [hia.parent / row["path"] for row in manifest["files"].values()]
    paths += [hia.parent / manifest[key]["path"] for key in ("derived_original", "oracle_main")]
    for path in paths:
        track(report, path)
    labelled = cases()
    frames = [value.source() for _, value in labelled]
    assert len(frames) == 10_783 and len(set(frames)) == len(frames)
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f"execute-{name}", report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == len(frames) * 24
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    results = list(struct.iter_unpack("<3Q", answers["checked"]))
    assert {answer[0] for answer in results} == set(range(7))
    expected = [reply(source, answer) for source, answer in zip(frames, results)]
    representatives = {}
    for (_, case), source, answer, body in zip(labelled, frames, results, expected):
        representatives.setdefault((case.operation, answer[0]), (source, body))
    assert len(representatives) == 11
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_status_counts=dict(Counter(answer[0] for answer in results)),
                  original_operation_status_counts=dict(Counter(f"{case.operation}:{answer[0]}" for (_, case), answer in zip(labelled, results))),
                  native_symbols=[])
    for filename, symbol in [("knowledge_query_rules.so", "f0"),
                             ("libcodex_hia_knowledge_query_rules.so", "codex_hia_knowledge_query_rules")]:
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
                for operation in range(1, 6):
                    source, body = representatives[(operation, 0)]
                    for length in (0, 1, 8, 33, 4096):
                        for capacity in (0, 191, 192, 289):
                            code, result = (SHORT, None) if capacity < 192 else (192, body)
                            probe.call(source, code, result, f"workspace/{operation}-{length}-{capacity}",
                                       capacity=capacity, workspace=b"W" * length)
                source, body = representatives[(4, 0)]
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
    report = {"schema": "codex.hia.knowledge-query-rules-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "whole_product_qualified": False, "daemon_activation_qualified": False,
              "semantic_reference": "Five exact original KG predicates, original error fields and post-charge used state; full signed time and unsigned budget values. Query shape uses the original usize len comparisons on logical lengths, with actual collection boundaries covered by the typed crate. No graph algorithm, query result, transaction or writer result is claimed by this pure gate."}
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
