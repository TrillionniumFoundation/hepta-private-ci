#!/usr/bin/env python3
"""Compare real HIA lifecycle entries with the exact original production methods."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import random
import struct
import time
from automation_interval_math_oracle import command, identity
from supervisor_lifecycle_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs
from test_supervisor_lifecycle_recovery import qualify as qualify_recovery

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2
LIMITS = {2: 4, 3: 2, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1, 11: 3, 12: 1,
          13: 1, 14: 1, 15: 1, 16: 4, 17: 0, 18: 0, 19: 0}
GENERATIONS = (0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64 - 1, U64)

def frame(operation, values):
    words = [1, operation] + [0] * 18
    for index, value in values.items():
        words[index] = value
    return struct.pack("<20Q", *words)

def cases():
    for observed in (0, 1):
        yield frame(1, {7: observed})
    for runtime, registry, fenced in itertools.product(GENERATIONS, GENERATIONS, (0, 1)):
        yield frame(2, {4: runtime, 5: registry, 6: fenced})
    for phase, observation, fenced, healthy, drained, due, release, pending, scheduled in itertools.product(
            range(5), range(3), range(2), range(2), range(2), range(2), range(4), range(2), range(2)):
        yield frame(3, {2: phase, 3: observation, 6: fenced, 8: healthy, 9: drained,
                        10: due, 11: release, 12: pending, 13: scheduled})
    for lifecycle, phase, fenced, runtime, registry in itertools.product(
            range(5), range(5), range(2), GENERATIONS, GENERATIONS):
        yield frame(4, {2: phase, 4: runtime, 5: registry, 6: fenced, 16: lifecycle})
    for active, release, pending, scheduled, due in itertools.product(
            range(2), range(4), range(2), range(2), range(2)):
        yield frame(5, {11: release, 12: pending, 13: scheduled, 14: active, 15: due})
    rng = random.Random(0x5355504552564953)
    for operation in range(1, 6):
        for _ in range(32):
            values = {index: rng.randrange(limit + 1) for index, limit in LIMITS.items()}
            values.update({4: rng.getrandbits(64), 5: rng.getrandbits(64)})
            yield frame(operation, values)

def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row

def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    assert "supervisor_lifecycle" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "supervisor_lifecycle.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.supervisor-lifecycle-buffer-contract.v1"
    assert contract["request"]["bytes"] == 160 and contract["reply"]["bytes"] == 224
    kernel = track(report, hia / "supervisor_lifecycle.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "supervisor_lifecycle_oracle.py",
             HERE / "supervisor_lifecycle_oracle_driver.rs", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "test_network_host_abi.py",
             HERE / "test_supervisor_lifecycle_recovery.py",
             HERE / "supervisor_lifecycle_recovery_driver.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/supervisor.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/runtime.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/control_admission.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/tick.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/tick_native.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/lifecycle_transition.rs",
             hia.parent / "codex-rs/hepta-supervisor/src/lifecycle_transition_tests.rs",
             hia.parent / "codex-rs/utils/hia-native/src/supervisor_lifecycle.rs"]
    paths.extend(hia.parent / row["fixture_path"] for group in ("sources", "sections")
                 for row in manifest[group].values())
    for path in paths:
        track(report, path)
    frames = list(cases())
    assert len(frames) == len(set(frames))
    binaries = compile_originals(work, args.rustc, report)
    source = work / "original-input.bin"
    source.write_bytes(b"".join(frames))
    report["original_input"] = track(report, source)
    answers = {}
    for name, binary in binaries.items():
        output = command([binary], work, "execute-" + name, report, stdin_path=source)
        answers[name] = output.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, output)
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    raw = answers["checked"]
    assert len(raw) == len(frames) * 224
    expected = [raw[offset:offset + 224] for offset in range(0, len(raw), 224)]
    actions = Counter()
    targets = set()
    fences = set()
    for request, reply in zip(frames, expected):
        words = struct.unpack("<8Q", reply[:64])
        assert words[0] == 1 and words[1] == struct.unpack_from("<Q", request, 8)[0]
        assert reply[64:] == request and words[6:] == (0, 0)
        actions[words[2]] += 1
        targets.add(words[4])
        fences.add(words[5])
    assert set(actions) == set(range(12)) and targets == {0, 1, 2} and fences == {0, 1}
    valid = frame(3, {2: 3, 10: 1})
    index = frames.index(valid)
    body = expected[index]
    malformed = []
    for length in [*range(160), 161, 168, 320]:
        malformed.append((f"source-length-{length}", valid[:length] + bytes(max(0, length - len(valid))), b""))
    for word, values in [(0, [0, 2, U64]), (1, [0, 6, U64])]:
        for value in values:
            request = bytearray(valid)
            struct.pack_into("<Q", request, word * 8, value)
            malformed.append((f"header-{word}-{value}", bytes(request), b""))
    for word, maximum in LIMITS.items():
        for value in [maximum + 1, U64]:
            request = bytearray(valid)
            struct.pack_into("<Q", request, word * 8, value)
            malformed.append((f"field-{word}-{value}", bytes(request), b""))
    for length in [1, 8, 31, 160]:
        malformed.append((f"workspace-{length}", valid, b"\x57" * length))
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_rust_oracle_executed=True, original_action_counts=dict(actions),
                  original_stage_counts=dict(Counter(struct.unpack_from("<Q", value, 8)[0] for value in frames)),
                  generation_boundary_values=list(GENERATIONS), native_symbols=[])
    for filename, symbol in [("supervisor_lifecycle.so", "f0"),
                             ("libcodex_hia_supervisor_lifecycle.so", "codex_hia_supervisor_lifecycle")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (request, expected_body) in enumerate(zip(frames, expected)):
                    probe.call(request, 224, expected_body, f"original/{index}", capacity=224)
                for capacity in range(224):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [225, 240, 4096]:
                    probe.call(valid, 224, body, f"capacity/{capacity}", capacity=capacity)
                for label, request, workspace in malformed:
                    for capacity in [0, 223, 224, 261]:
                        probe.call(request, INVALID, None, f"malformed/{label}-{capacity}",
                                   capacity=capacity, workspace=workspace)
                def concurrent(index):
                    chosen = index * 71 % len(frames)
                    probe.call(frames[chosen], 224, expected[chosen], f"concurrent/{index}", capacity=224)
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                stream.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"]
    recovery_path = args.report.with_suffix(".recovery.json")
    try:
        qualify_recovery(args.rustc, recovery_path)
    finally:
        if recovery_path.is_file():
            recovery = json.loads(recovery_path.read_bytes())
            report["failure_recovery"] = {
                "report": track(report, recovery_path),
                **{key: recovery[key] for key in ("passed", "recovery_cases", "counters",
                                                "actual_hia_executed", "scripted_abi", "counting_io")},
            }
            for path, expected_sha in recovery["inputs"].items():
                if path in report["inputs"]:
                    assert report["inputs"][path] == expected_sha, f"recovery input changed: {path}"
                assert track(report, path)["sha256"] == expected_sha
    report.update(passed=True, native_buffer_guards_unchanged=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists()
    assert not args.report.with_suffix(".recovery.json").exists()
    assert not args.report.with_suffix(".recovery.sources").exists()
    report = dict(schema="codex.hia.supervisor-lifecycle-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  supervisor_owner_migrated=False,
                  semantic_reference="Pinned complete production tick methods with recording effect owners.")
    started = time.monotonic()
    failure = None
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
