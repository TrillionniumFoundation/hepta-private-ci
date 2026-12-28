#!/usr/bin/env python3
"""Compare both actual HIA capacity ABI entries with the frozen original Rust."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import random
import struct
import time

from automation_interval_math_oracle import identity
from automation_interval_math_oracle import command
from compact_capacity_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2
LIMITS = (67108864, 134217728, 134217728, 67108864, 335544320, 469762048)


def cases():
    rows = [tuple(limit + delta for limit, delta in zip(LIMITS, deltas))
            for deltas in itertools.product((-1, 0, 1), repeat=6)]
    rows += [tuple(U64 if mask & (1 << index) else limit
                   for index, limit in enumerate(LIMITS)) for mask in range(64)]
    for index, limit in enumerate(LIMITS):
        for value in [0, 1, limit - 1, limit, limit + 1, (1 << 32) - 1,
                      1 << 32, (1 << 63) - 1, 1 << 63, U64 - 1, U64]:
            row = list(LIMITS)
            row[index] = value
            rows.append(tuple(row))
    rng = random.Random(0x434F4D5041435455)
    for _ in range(4096):
        rows.append(tuple(rng.getrandbits(64) for _ in LIMITS))
        rows.append(tuple(rng.randrange(limit + 2) for limit in LIMITS))
    return list(dict.fromkeys(rows))


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def frame(row):
    return struct.pack("<8Q", 1, *row, 0)


def reply(raw, status):
    assert len(raw) == 64 and status in range(7)
    return struct.pack("<2Q", 1, status) + raw + bytes(16)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    assert "compact_capacity" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "compact_capacity.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.compact-capacity-buffer-contract.v1"
    kernel = track(report, hia / "compact_capacity.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 64 and contract["reply"]["bytes"] == 96
    assert tuple(contract["limits_bytes"]) == LIMITS
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "compact_capacity_oracle.py", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py",
             hia.parent / manifest["fixture_path"], hia.parent / manifest["section_path"],
             hia.parent / "codex-rs/hepta-compact-engine/src/operational_contract.rs",
             hia.parent / "codex-rs/hepta-compact-engine/src/compact_capacity_native.rs",
             hia.parent / "codex-rs/utils/hia-native/src/compact_capacity.rs"]
    for path in paths:
        track(report, path)
    values = cases()
    frames = [frame(value) for value in values]
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
        assert len(answers[name]) == 8 * len(values)
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    statuses = [word[0] for word in struct.iter_unpack("<Q", answers["checked"])]
    assert set(statuses) == set(range(7))
    expected = [reply(raw, status) for raw, status in zip(frames, statuses)]
    valid = frame(LIMITS)
    valid_body = reply(valid, 0)
    assert expected[frames.index(valid)] == valid_body
    malformed = [(f"length-{length}", valid[:length] + bytes(max(0, length - 64)))
                 for length in [*range(64), 65, 72, 128]]
    for index, values in [(0, [0, 2, U64]), (7, [1, U64])]:
        for value in values:
            words = list(struct.unpack("<8Q", valid))
            words[index] = value
            malformed.append((f"word-{index}-{value}", struct.pack("<8Q", *words)))
    report.update(original_cases=len(frames), original_status_counts=dict(Counter(statuses)),
                  original_profiles_equal=True, original_rust_oracle_executed=True,
                  numeric_domain="Complete u64 / x86_64 usize counts, with no resource-payload allocation.",
                  native_symbols=[])
    for filename, symbol in [("compact_capacity.so", "f0"),
                             ("libcodex_hia_compact_capacity.so", "codex_hia_compact_capacity")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (raw, body) in enumerate(zip(frames, expected)):
                    probe.call(raw, 96, body, f"original/{index}", capacity=96)
                for capacity in range(96):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [97, 112, 257]:
                    probe.call(valid, 96, valid_body, f"capacity/{capacity}", capacity=capacity)
                for label, raw in malformed:
                    for capacity in [0, 95, 96, 137]:
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for size in [1, 8, 33]:
                    for capacity in [0, 95, 96, 137]:
                        probe.call(valid, INVALID, None, f"workspace/{size}-{capacity}",
                                   capacity=capacity, workspace=b"W" * size)

                def concurrent(index):
                    chosen = index * 71 % len(frames)
                    probe.call(frames[chosen], 96, expected[chosen],
                               f"concurrent/{index}", capacity=96)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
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
    report = dict(schema="codex.hia.compact-capacity-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  compact_engine_owner_migrated=False,
                  semantic_reference="Exact original six-domain capacity validator from the pinned Rust Git blob.")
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
    print(json.dumps({key: report[key] for key in ["passed", "original_cases", "native_calls"]}))


if __name__ == "__main__":
    main()
