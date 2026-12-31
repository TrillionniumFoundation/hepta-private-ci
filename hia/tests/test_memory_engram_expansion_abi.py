#!/usr/bin/env python3
"""Compare real HIA graph expansion with the complete frozen original Rust impl."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import random
import struct
import time

from automation_interval_math_oracle import command, identity
from memory_engram_expansion_oracle import MANIFEST, compile_originals
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
U64 = (1 << 64) - 1


def cases():
    weights = [0, 1, -1, 1 << 32, -(1 << 32), (1 << 63) - 1, -(1 << 63),
               (1 << 32) - 1, -((1 << 32) + 1)]
    patterns = [(0, 255, 255), (255, 0, 255), (255, 255, 0), (0, 1, 255),
                (1, 255, 255), (255, 255, 255), (0, 0, 255), (0, 1, 2)]
    for relation, weight, hops, distance in itertools.product(
            range(8), weights, (0, 1, 2, 255), patterns):
        # Preserve order, repeated endpoints and a self edge from the private input domain.
        edges = [(0, 1, relation, weight), (1, 2, relation, weight),
                 (0, 1, relation, weight), (2, 2, relation, weight)]
        yield f"relations/{relation}/{weight}/{hops}/{distance}", hops, distance, edges
    yield "empty", 255, (), []
    yield "no-edges", 2, (0, 255, 1), []
    yield "seed-zero-drive-distance", 2, (0, 255, 255), [(0, 1, 2, -1), (1, 2, 2, 1)]
    yield "reverse-association", 2, (255, 255, 0), [(0, 1, 0, -1), (1, 2, 0, -1)]
    yield "reverse-contradiction", 2, (255, 255, 0), [(0, 1, 7, -1), (1, 2, 7, -1)]
    yield "directed-no-reverse", 2, (255, 255, 0), [(0, 1, 6, -1), (1, 2, 6, -1)]
    yield "zero-weight-inert", 2, (0, 255, 255), [(0, 1, 7, 0), (1, 2, 0, 1)]
    yield "no-hop-zero-change-stops", 255, (0, 1, 255), [(1, 2, 2, 1)]
    for count in (254, 255, 256, 257):
        edges = [(index, index + 1, 2, -1) for index in range(count - 1)]
        for hops in (0, 1, 2, 254, 255):
            yield f"full-u8-chain/{count}/{hops}", hops, [0] + [255] * (count - 1), edges
            yield f"reverse-edge-order/{count}/{hops}", hops, [0] + [255] * (count - 1), edges[::-1]
    chain = [(index, index + 1, 2, -1) for index in range(256)]
    for hops in range(256):
        yield f"every-u8-hop/{hops}", hops, [0] + [255] * 256, chain
    rng = random.Random(0x454E4752414D4558)
    for index in range(2048):
        count = rng.randrange(1, 65)
        distance = [rng.choice([0, 255, 255, rng.randrange(256)]) for _ in range(count)]
        hops = rng.choice([0, 1, 2, 3, 254, 255, rng.randrange(256)])
        edges = [(rng.randrange(count), rng.randrange(count), rng.randrange(8),
                  rng.choice(weights) if index % 2 else rng.getrandbits(64) - (1 << 63))
                 for _ in range(rng.randrange(129))]
        yield f"generated/{index}", hops, distance, edges
    distance = [0] + [255] * 4095
    edges = [(index % 4096, (index + 1) % 4096, index % 8,
              -(1 << 63) if index % 3 else (1 << 63) - 1) for index in range(32768)]
    yield "maximum-capacity", 2, distance, edges
    yield "maximum-capacity-hop-zero", 0, distance, edges
    yield "maximum-capacity-zero-weights", 255, distance, [(s, t, r, 0) for s, t, r, _ in edges]
    yield "maximum-nodes-no-edges", 255, distance, []


def frame(case):
    _name, hops, distance, edges = case
    return (struct.pack("<8Q", 1, len(distance), len(edges), hops, 0, 0, 0, 0)
            + b"".join(struct.pack("<Q", value) for value in distance)
            + b"".join(struct.pack("<Qq", source | target << 16 | relation << 32, weight)
                       for source, target, relation, weight in edges))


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
        body = raw[offset:offset + size]
        assert len(body) == size and 64 <= size <= 32832
        answers.append(body)
        offset += size
    assert offset == len(raw) and len(answers) == count
    return answers


def malformed_frames(valid):
    malformed = []
    for length in [*range(64), 65, len(valid) - 1, len(valid) + 1, len(valid) + 16]:
        raw = valid[:length] + bytes(max(0, length - len(valid)))
        malformed.append((f"source-length-{length}", raw, b""))
    for index, values in [(0, [0, 2, U64]), (1, [4097, U64]),
                          (2, [32769, U64]), (3, [256, U64]),
                          (4, [1, U64]), (5, [1]), (6, [1]), (7, [1])]:
        for value in values:
            raw = bytearray(valid)
            struct.pack_into("<Q", raw, index * 8, value)
            malformed.append((f"header-{index}-{value}", bytes(raw), b""))
    count = struct.unpack_from("<Q", valid, 8)[0]
    for index in range(count):
        for value in (256, U64):
            raw = bytearray(valid)
            struct.pack_into("<Q", raw, 64 + 8 * index, value)
            malformed.append((f"distance-{index}-{value}", bytes(raw), b""))
    edge_base = 64 + 8 * count
    for packed in [1 << 35, U64, count, count << 16, (1 << 35) | 1]:
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, edge_base, packed)
        malformed.append((f"edge-{packed}", bytes(raw), b""))
    malformed.append(("node-limit-exact-extent",
                      frame(("over", 2, [255] * 4097, [])), b""))
    malformed.append(("edge-limit-exact-extent",
                      frame(("over", 2, [0, 255], [(0, 1, 0, 1)] * 32769)), b""))
    malformed.append(("empty-nodes-with-edge", frame(("bad", 2, [], [(0, 0, 0, 1)])), b""))
    for work in (b"\0", b"\xA5" * 8, b"\0" * 64):
        malformed.append((f"workspace-{len(work)}", valid, work))
    return malformed


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    repo = hia.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    assert "memory_engram_expansion" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "memory_engram_expansion.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.memory-engram-expansion-buffer-contract.v1"
    assert (contract["maximum_nodes"], contract["maximum_synapses"]) == (4096, 32768)
    kernel = track(report, hia / "memory_engram_expansion.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "memory_engram_expansion_oracle.py",
             HERE / "memory_engram_expansion_oracle_driver.rs", MANIFEST, contract_path,
             HERE / "automation_interval_math_oracle.py", HERE / "test_automation_interval_math_abi.py",
             HERE / "automation_interval_math_cases.py", HERE / "test_network_host_abi.py",
             repo / "codex-rs/hepta-memory-retrieval/src/engram.rs",
             repo / "codex-rs/hepta-memory-retrieval/src/engram_expansion.rs",
             repo / "codex-rs/hepta-memory-retrieval/src/engram_expansion_tests.rs",
             repo / "codex-rs/utils/hia-native/src/engram_expansion.rs"]
    paths.extend(repo / row["fixture_path"] for row in manifest["retained_files"])
    paths.append(repo / manifest["section"]["path"])
    for path in paths:
        track(report, path)
    values = list(cases())
    assert len({row[0] for row in values}) == len(values)
    assert {row[1] for row in values} == set(range(256))
    frames = [frame(value) for value in values]
    assert max(map(len, frames)) == 64 + 8 * 4096 + 16 * 32768 == 557120 < 1048576
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<Q", len(raw)) + raw for raw in frames))
    report["original_input"] = track(report, input_path)
    answers = {}
    for name, binary in binaries.items():
        path = command([binary], work, "execute-" + name, report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault("original_outputs", {})[name] = track(report, path)
    assert answers["checked"] == answers["optimized"], "original differs across overflow profiles"
    expected = parse_answers(answers["checked"], len(frames))
    assert max(map(len, expected)) == 32832 < 1048576
    by_name = {row[0]: (raw, body) for row, raw, body in zip(values, frames, expected)}
    for name, distances in [
            ("seed-zero-drive-distance", (0, 1, 2)), ("reverse-association", (2, 1, 0)),
            ("reverse-contradiction", (2, 1, 0)), ("directed-no-reverse", (255, 255, 0)),
            ("zero-weight-inert", (0, 255, 255)), ("no-hop-zero-change-stops", (0, 1, 255))]:
        assert tuple(word[0] for word in struct.iter_unpack("<Q", by_name[name][1][64:])) == distances
    valid, valid_body = by_name["seed-zero-drive-distance"]
    needed = len(valid_body)
    malformed = malformed_frames(valid)
    report.update(generated_cases_against_original=len(frames), original_profiles_equal=True,
                  original_rust_oracle_executed=True, original_existing_tests_replaced=False,
                  full_capacity_cases=3, maximum_nodes_executed=4096, maximum_edges_executed=32768,
                  maximum_source_bytes=557120, maximum_output_bytes=32832,
                  full_u8_hops_executed=True, signed_i64_extrema_and_bit_patterns_executed=True,
                  native_symbols=[])
    for filename, symbol in [("memory_engram_expansion.so", "f0"),
                             ("libcodex_hia_memory_engram_expansion.so",
                              "codex_hia_memory_engram_expansion")]:
        library = directory / filename
        track(report, library)
        transcript = work / (symbol + ".jsonl")
        entry = dict(filename=filename, symbol=symbol, attempted={}, verified={})
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as stream:
            probe = Probe(library, symbol, stream)
            try:
                for index, (raw, body) in enumerate(zip(frames, expected)):
                    probe.call(raw, len(body), body, f"original/{index}", capacity=len(body))
                for capacity in range(needed):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in (needed + 1, needed + 16, needed + 129):
                    probe.call(valid, needed, valid_body, f"capacity/{capacity}", capacity=capacity)
                largest, largest_body = by_name["maximum-capacity"]
                probe.call(largest, SHORT, None, "maximum/short", capacity=len(largest_body) - 1)
                probe.call(largest, len(largest_body), largest_body,
                           "maximum/tail", capacity=len(largest_body) + 129)
                for label, source, workspace in malformed:
                    for capacity in (0, needed - 1, needed, needed + 41):
                        probe.call(source, INVALID, None, f"malformed/{label}-{capacity}",
                                   capacity=capacity, workspace=workspace)

                def concurrent(index):
                    chosen = index * 71 % (len(frames) - 4)
                    body = expected[chosen]
                    probe.call(frames[chosen], len(body), body,
                               f"concurrent/{index}", capacity=len(body))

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
    report = dict(schema="codex.hia.memory-engram-expansion-abi.v1", passed=False, inputs={},
                  generated_cases_against_original=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  memory_retrieval_owner_migrated=False,
                  semantic_reference="Byte-exact complete original IndexedSnapshot struct/impl "
                  "from the pinned Rust Git blob; framing does not implement expansion.")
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
    print(json.dumps({key: report[key] for key in
                      ("passed", "generated_cases_against_original", "native_calls")}))


if __name__ == "__main__":
    main()
