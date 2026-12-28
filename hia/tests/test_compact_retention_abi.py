#!/usr/bin/env python3
"""Compare both real HIA retention ABI entries with the exact original Rust loop."""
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
from compact_retention_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
U32 = (1 << 32) - 1
INVALID, SHORT = U32, U32 - 1


def cases():
    for records, byte_limit, token_limit, mask in itertools.product(
            (0, 1, 2, 3, U32), (0, 1, 3, 4, 5, U64), (0, 1, 2, 3, U64), range(8)):
        yield (records, byte_limit, token_limit), [(4, 2, mask & 1 != 0),
                                                   (1, 1, mask & 2 != 0), (1, 1, mask & 4 != 0)]
    for value in (0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64 - 1, U64):
        for protected in (False, True):
            yield (U32, U64, U64), [(value, 1, protected), (1, value, True)]
            yield (1, value, value), [(1, value, protected), (value, 1, False)]
    yield (3, 3, 3), [(9, 1, False), (1, 1, False), (2, 1, False)]
    yield (0, 0, 0), [(U64, 0, False), (1, 0, True)]
    yield (0, 0, 0), [(U64, 0, True), (1, 0, False)]
    yield (0, 0, 0), []
    rng = random.Random(0x524554454E54494F)
    for case in range(4096):
        count = rng.randrange(17)
        costs = [(rng.getrandbits(64), rng.getrandbits(64), rng.randrange(7) == 0)
                 for _ in range(count)]
        if case % 2 == 0:
            costs = [(b % 32, t % 32, p) for b, t, p in costs]
            limits = (rng.randrange(17), rng.randrange(257), rng.randrange(257))
        else:
            limits = (rng.randrange(17), rng.getrandbits(64), rng.getrandbits(64))
        yield limits, costs
    for maximum in (4096, 65535, 65536):
        yield (maximum, 65536, 65536), [(1, 1, index < 4096) for index in range(65536)]


def frame(case):
    limits, rows = case
    return struct.pack("<8Q", 1, len(rows), *limits, 0, 0, 0) + b"".join(
        struct.pack("<4Q", byte_count, token_count, protected, 0)
        for byte_count, token_count, protected in rows)


def transport(raw):
    rows = list(struct.iter_unpack("<4Q", raw[64:]))
    source = b"".join(struct.pack("<2Q", byte_count, protected)
                      for byte_count, _tokens, protected, _reserved in rows)
    workspace = raw[:64] + b"".join(struct.pack("<Q", tokens)
                                   for _bytes, tokens, _protected, _reserved in rows)
    assert len(source) <= 1048576 and len(workspace) <= 1048576
    return source, workspace


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report["inputs"][str(path)] = row["sha256"]
    return row


def parse_answers(raw, count):
    answers = []
    offset = 0
    while offset < len(raw):
        size, = struct.unpack_from("<Q", raw, offset)
        offset += 8
        answer = raw[offset:offset + size]
        assert len(answer) == size
        answers.append(answer)
        offset += size
    assert offset == len(raw) and len(answers) == count
    return answers


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    assert "compact_retention" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "compact_retention.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.compact-retention-buffer-contract.v1"
    assert contract["maximum_inputs"] == 65536
    kernel = track(report, hia / "compact_retention.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "compact_retention_oracle.py", HERE / "compact_retention_oracle_driver.rs",
             MANIFEST, contract_path, HERE / "automation_interval_math_oracle.py",
             HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
             HERE / "test_network_host_abi.py",
             hia.parent / "codex-rs/hepta-compact-engine/src/durable_v2/qualified.rs",
             hia.parent / "codex-rs/hepta-compact-engine/src/durable_v2/retention.rs",
             hia.parent / "codex-rs/hepta-compact-engine/src/durable_v2/retention_native.rs",
             hia.parent / "codex-rs/hepta-compact-engine/src/durable_v2/retention_tests.rs",
             hia.parent / "codex-rs/utils/hia-native/src/compact_retention.rs"]
    paths.extend(hia.parent / manifest[key] for key in
                 ("fixture_path", "section_path", "expression_path", "helper_path"))
    for path in paths:
        track(report, path)
    values = list(cases())
    frames = [frame(value) for value in values]
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(raw)) + raw for raw in frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert answers["checked"] == answers["optimized"], "original depends on overflow profile"
    expected = parse_answers(answers["checked"], len(frames))
    statuses = [struct.unpack_from("<Q", body, 8)[0] for body in expected]
    assert set(statuses) == {0, 1, 2}
    non_prefix = frames.index(frame(((3, 3, 3), [(9, 1, False), (1, 1, False), (2, 1, False)])))
    assert struct.unpack_from("<3Q", expected[non_prefix], 128) == (0, 1, 1)
    valid = frames[non_prefix]
    valid_body = expected[non_prefix]
    needed = len(valid_body)
    valid_source, valid_workspace = transport(valid)
    malformed = []
    for length in [0, 1, 15, len(valid_source) - 1, len(valid_source) + 1, len(valid_source) + 16]:
        source = valid_source[:length] + bytes(max(0, length - len(valid_source)))
        malformed.append((f"source-length-{length}", source, valid_workspace))
    for length in [*range(64), 65, len(valid_workspace) - 1, len(valid_workspace) + 1, len(valid_workspace) + 8]:
        workspace = valid_workspace[:length] + bytes(max(0, length - len(valid_workspace)))
        malformed.append((f"workspace-length-{length}", valid_source, workspace))
    for index, bad_values in [(0, [0, 2, U64]), (1, [65537, U64]), (2, [1 << 32, U64]),
                              (5, [1, U64]), (6, [1]), (7, [1])]:
        for value in bad_values:
            workspace = bytearray(valid_workspace)
            struct.pack_into("<Q", workspace, index * 8, value)
            malformed.append((f"header-{index}-{value}", valid_source, bytes(workspace)))
    for index in [1, 3, 5]:
        for value in [2, U64]:
            source = bytearray(valid_source)
            struct.pack_into("<Q", source, index * 8, value)
            malformed.append((f"protected-{index}-{value}", bytes(source), valid_workspace))
    report.update(original_cases=len(frames), original_status_counts=dict(Counter(statuses)),
                  original_profiles_equal=True, original_rust_oracle_executed=True,
                  full_capacity_cases=3, maximum_inputs_executed=65536,
                  numeric_domain="Full u64 costs/budgets and original u32 record limit; full 65536 input transport.",
                  native_symbols=[])
    for filename, symbol in [("compact_retention.so", "f0"),
                             ("libcodex_hia_compact_retention.so", "codex_hia_compact_retention")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (raw, body) in enumerate(zip(frames, expected)):
                    source, workspace = transport(raw)
                    probe.call(source, len(body), body, f"original/{index}", capacity=len(body), workspace=workspace)
                for capacity in range(needed):
                    probe.call(valid_source, SHORT, None, f"capacity/{capacity}", capacity=capacity, workspace=valid_workspace)
                for capacity in [needed + 1, needed + 16, needed + 129]:
                    probe.call(valid_source, needed, valid_body, f"capacity/{capacity}", capacity=capacity, workspace=valid_workspace)
                for label, source, workspace in malformed:
                    for capacity in [0, needed - 1, needed, needed + 41]:
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}",
                                   capacity=capacity, workspace=workspace)

                def concurrent(index):
                    chosen = index * 71 % (len(frames) - 3)
                    body = expected[chosen]
                    source, workspace = transport(frames[chosen])
                    probe.call(source, len(body), body, f"concurrent/{index}", capacity=len(body), workspace=workspace)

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
    report = dict(schema="codex.hia.compact-retention-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  compact_engine_owner_migrated=False,
                  semantic_reference="Exact original ordered retention loop from the pinned durable qualified Rust Git blob.")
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
