#!/usr/bin/env python3
"""Execute both real HIA plan entries against the frozen original Rust plan."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from objective_compile_plan_cases import cases, fixture, frame, invalid_cases
from objective_compile_plan_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def parse_answers(data, count):
    answers = []
    at = 0
    while at < len(data):
        length, = struct.unpack_from("<Q", data, at)
        at += 8
        answer = data[at:at + length]
        assert len(answer) == length
        answers.append(answer)
        at += length
    assert at == len(data) and len(answers) == count
    return answers


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    root = hia.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    assert "objective_compile_plan" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "objective_compile_plan.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.objective-compile-plan-buffer-contract.v1"
    assert (contract["request"]["maximum_bytes"], contract["reply"]["maximum_bytes"]) == (150216, 8832)
    kernel = track(report, hia / "objective_compile_plan.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "objective_compile_plan_cases.py",
             HERE / "objective_compile_plan_oracle.py", HERE / "objective_compile_plan_oracle_driver.rs",
             MANIFEST, contract_path, HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py", root / "codex-rs/hepta-objective/src/compiler.rs",
             root / "codex-rs/hepta-objective/src/compiler_plan_native.rs",
             root / "codex-rs/hepta-objective/src/compiler_plan_codec.rs",
             root / "codex-rs/hepta-objective/src/compiler_plan_reply.rs",
             root / "codex-rs/hepta-objective/src/compiler_plan_tests.rs",
             root / "codex-rs/utils/hia-native/src/objective_compile_plan.rs"]
    paths.extend(root / row["fixture_path"] for row in manifest["sources"])
    paths.extend(root / row["path"] for row in manifest["extractions"])
    for path in paths:
        track(report, path)
    values = list(cases())
    labels, frames = zip(*values)
    assert max(map(len, frames)) == 150216
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(raw)) + raw for raw in frames))
    report["original_input"] = track(report, input_path)
    profiles = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        profiles[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert profiles["checked"] == profiles["optimized"], "original depends on overflow profile"
    expected = parse_answers(profiles["checked"], len(frames))
    assert max(map(len, expected)) == 8832
    selected = frame(fixture((4, 4, 4, 4, 4)))
    selected_index = frames.index(selected)
    selected_body = expected[selected_index]
    needed = len(selected_body)
    malformed = list(invalid_cases(selected))
    report.update(original_cases=len(frames), original_case_groups=dict(Counter(labels)),
                  original_profiles_equal=True, original_rust_oracle_executed=True,
                  maximum_input_bytes_executed=150216, maximum_reply_bytes_executed=8832,
                  full_capacity_cases=sum(label.startswith("full-capacity") for label in labels),
                  native_symbols=[])
    for filename, symbol in [("objective_compile_plan.so", "f0"),
                             ("libcodex_hia_objective_compile_plan.so", "codex_hia_objective_compile_plan")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (raw, body) in enumerate(zip(frames, expected)):
                    probe.call(raw, len(body), body, f"original/{index}", capacity=len(body), workspace=b"")
                for capacity in range(needed):
                    probe.call(selected, SHORT, None, f"capacity/{capacity}", capacity=capacity, workspace=b"")
                for capacity in (needed + 1, needed + 17, needed + 129):
                    probe.call(selected, needed, selected_body, f"capacity/{capacity}",
                               capacity=capacity, workspace=b"")
                for label, raw, workspace in malformed:
                    for capacity in (0, needed - 1, needed, needed + 41):
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}",
                                   capacity=capacity, workspace=workspace)

                def concurrent(index):
                    chosen = index * 71 % len(frames)
                    body = expected[chosen]
                    probe.call(frames[chosen], len(body), body, f"concurrent/{index}",
                               capacity=len(body), workspace=b"")

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(128)))
            finally:
                stream.flush()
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
    report = dict(schema="codex.hia.objective-compile-plan-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  objective_compiler_owner_migrated=False)
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values())
                                                for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "qualification input changed"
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
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()
