#!/usr/bin/env python3
"""Compare both native federation terminal entries with original Rust expressions."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import struct
import time

from automation_interval_math_oracle import command, identity
from federation_terminal_plan_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def frame(state, maximum, count, completeness, horizons, generation, remote_generation):
    return (struct.pack("<10Q", 1, state, maximum, count, completeness, *horizons, 0)
            + generation + remote_generation)


def cases():
    generation = bytes(range(1, 33))
    other = generation[:-1] + bytes([generation[-1] ^ 1])
    for count in range(513):
        for maximum in sorted({1, max(1, count), min(512, count + 1), 512}):
            for state in range(3):
                for remote in (generation, other):
                    for completeness in (1, 2 if count == 0 else 0):
                        yield frame(state, maximum, count, completeness,
                                    (U64, U64 - 1, U64 - 2, U64), generation, remote)
    for value in (1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1,
                  1 << 63, (1 << 63) + 1, U64 - 1, U64):
        for selected in range(4):
            horizons = [U64] * 4
            horizons[selected] = value
            for state in range(3):
                yield frame(state, 2, 5, 0, horizons, generation, generation)
    for index in range(32):
        remote = bytearray(generation)
        remote[index] ^= 0x80
        for state in range(3):
            yield frame(state, 512, 512, 0, (10, 20, 30, 40), generation, bytes(remote))
    rng = random.Random(0x4645444552415445)
    for _ in range(1024):
        count = rng.randrange(513)
        maximum = rng.randrange(1, 513)
        generation = rng.randbytes(32)
        remote = generation if rng.randrange(2) else rng.randbytes(32)
        completeness = 1 if rng.randrange(2) else (2 if count == 0 else 0)
        yield frame(rng.randrange(3), maximum, count, completeness,
                    [rng.getrandbits(64) or 1 for _ in range(4)], generation, remote)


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
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    assert "federation_terminal_plan" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "federation_terminal_plan.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.federation-terminal-plan-buffer-contract.v1"
    kernel = track(report, hia / "federation_terminal_plan.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "federation_terminal_plan_oracle.py",
             HERE / "federation_terminal_plan_oracle_driver.rs", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py",
             hia.parent / "codex-rs/hepta-memory-federation/src/v2.rs",
             hia.parent / "codex-rs/hepta-memory-federation/src/v2_tests.rs",
             hia.parent / "codex-rs/hepta-memory-federation/src/terminal_plan.rs",
             hia.parent / "codex-rs/hepta-memory-federation/src/terminal_plan_tests.rs",
             hia.parent / "codex-rs/utils/hia-native/src/federation_terminal_plan.rs"]
    paths.extend(hia.parent / manifest[key] for key in (
        "fixture_path", "section_path", "expression_path", "expiry_path", "declarations_path"))
    for path in paths:
        track(report, path)
    frames = list(cases())
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    assert len(answers["checked"]) == 208 * len(frames)
    expected = [answers["checked"][i:i + 208] for i in range(0, len(answers["checked"]), 208)]
    populations = Counter((struct.unpack_from("<Q", body, 24)[0],
                           struct.unpack_from("<Q", body, 32)[0]) for body in expected)
    assert set(populations) == {(0, 0), (1, 0), (2, 0), (1, 1), (1, 2)}
    valid, valid_body = frames[0], expected[0]
    malformed = []
    for size in [*range(144), 145, 152, 1048576]:
        raw = valid[:size] + bytes(max(0, size - len(valid)))
        malformed.append((f"extent-{size}", raw, b""))
    for size in (1, 8, 144):
        malformed.append((f"workspace-{size}", valid, bytes(size)))
    for index, values in [
            (0, (0, 2, U64)), (1, (3, U64)), (2, (0, 513, U64)),
            (3, (513, U64)), (4, (3, U64)), (5, (0,)), (6, (0,)),
            (7, (0,)), (8, (0,)), (9, (1, U64))]:
        for value in values:
            raw = bytearray(valid)
            struct.pack_into("<Q", raw, index * 8, value)
            malformed.append((f"field-{index}-{value}", bytes(raw), b""))
    for offset in (80, 112):
        raw = bytearray(valid)
        raw[offset:offset + 32] = bytes(32)
        malformed.append((f"zero-generation-{offset}", bytes(raw), b""))
    for count, completeness in [(0, 0), (1, 2)]:
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, 24, count)
        struct.pack_into("<Q", raw, 32, completeness)
        malformed.append((f"shape-{count}-{completeness}", bytes(raw), b""))
    report.update(original_cases=len(frames), original_profiles_equal=True,
                  original_rust_oracle_executed=True, maximum_items_executed=512,
                  count_values_exercised=513, native_symbols=[],
                  decision_populations={str(key): value for key, value in sorted(populations.items())},
                  numeric_domain="Original count limits and complete u64 expiry representation; equality checks inspect all 32 generation bytes.")
    for filename, symbol in [
            ("federation_terminal_plan.so", "f0"),
            ("libcodex_hia_federation_terminal_plan.so", "codex_hia_federation_terminal_plan")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (raw, body) in enumerate(zip(frames, expected)):
                    probe.call(raw, 208, body, f"original/{index}", capacity=208, workspace=b"")
                for capacity in range(208):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity, workspace=b"")
                for capacity in (209, 224, 337):
                    probe.call(valid, 208, valid_body, f"capacity/{capacity}", capacity=capacity, workspace=b"")
                for label, raw, workspace in malformed:
                    for capacity in (0, 207, 208, 249):
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}",
                                   capacity=capacity, workspace=workspace)
                def concurrent(index):
                    chosen = index * 71 % len(frames)
                    probe.call(frames[chosen], 208, expected[chosen], f"concurrent/{index}",
                               capacity=208, workspace=b"")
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
    report = dict(schema="codex.hia.federation-terminal-plan-abi.v1", passed=False,
                  inputs={}, original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  federation_owner_migrated=False,
                  semantic_reference="Exact terminal selection and expiry expressions from the original V2 Git blob.")
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values())
                                     for row in report.get("native_symbols", []))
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
