#!/usr/bin/env python3
"""Qualify real native F32LE vectors against frozen checked/optimized Rust."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import sys
import time

from automation_interval_math_oracle import command, identity
from neuron_f32_q24_cases import cases
from neuron_f32_q24_oracle import FIXTURE, compile_originals
from neuron_f32le_q24_cases import LENGTHS, malformed, request, vectors
from test_automation_interval_math_abi import Guard, Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def track(report, path):
    path = path.resolve(strict=True)
    row = identity(path)
    old = report["inputs"].get(str(path))
    assert old is None or old == row["sha256"], "qualification input changed"
    report["inputs"][str(path)] = row["sha256"]
    return row


def expected(words, authority):
    values = []
    for coordinate, word in enumerate(words):
        status, value = authority[word]
        if status:
            return struct.pack("<5Q", 1, len(words), status, coordinate, word)
        values.append(value)
    return struct.pack("<5Q", 1, len(words), 0, 0, 0) + b"".join(
        struct.pack("<Q", value) for value in values)


def bulk_call(probe, word, body, output):
    raw = request((word,))
    source = Guard(raw)
    reply = Guard(bytes([0x6D]) * 56)
    workspace = Guard(b"")
    code = probe.function(source.pointer, len(raw), reply.pointer, 56, workspace.pointer, 0)
    actual = bytes(reply.raw)[33:89]
    output.write(struct.pack("<Q", code) + actual)
    assert code == len(body), (hex(word), code, len(body))
    source.verify(raw)
    workspace.verify(b"")
    reply.verify(body + bytes([0x6D]) * (56 - len(body)))


def admit_outer(root, report):
    fixture = root / "hia/tests/fixtures/neuron_f32le_q24_v1"
    manifest = json.loads((fixture / "manifest.json").read_bytes())
    assert manifest["schema"] == "codex.hia.neuron-f32le-q24-original.v1"
    assert manifest["revision"] == "be4d6c1def35f59c0cac7a989c9842b21e891674"
    assert len(manifest["files"]) == 5
    track(report, fixture / "manifest.json")
    for row in manifest["files"]:
        frozen = root / row["fixture"]
        actual = track(report, frozen)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        live = root / row["path"]
        track(report, live)
        if live.name != "multimodal_f32_input.rs":
            assert live.read_bytes() == frozen.read_bytes(), "original shared seam or test changed"
    report["outer_source_authority"] = manifest


def run(args, report):
    root = HERE.parent.parent
    hia = HERE.parent
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    lock = json.loads((hia / "toolchain.json").read_bytes())
    assert list(build["modules"]) == lock["modules"]
    assert "neuron_f32le_q24" in build["modules"]
    contract_path = hia / "neuron_f32le_q24.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.neuron-f32le-q24-buffer-contract.v1"
    assert contract["abi"] == "borrowed-buffers-u32-v1"
    assert contract["symbol"] == "codex_hia_neuron_f32le_q24"
    assert contract["request"]["count_min"] == 1 and contract["request"]["count_max"] == 4096
    kernel = track(report, hia / "neuron_f32le_q24.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    for path in [Path(__file__), HERE / "neuron_f32le_q24_cases.py",
                 HERE / "neuron_f32_q24_cases.py", HERE / "neuron_f32_q24_oracle.py",
                 HERE / "neuron_f32_q24_original.rs", HERE / "automation_interval_math_oracle.py",
                 HERE / "test_automation_interval_math_abi.py", HERE / "automation_interval_math_cases.py",
                 HERE / "test_network_host_abi.py", contract_path,
                 root / "codex-rs/hepta-neuron/src/multimodal_f32_input_native.rs",
                 root / "codex-rs/hepta-neuron/src/lib.rs", root / "codex-rs/hepta-neuron/Cargo.toml",
                 root / "codex-rs/utils/hia-native/Cargo.toml", root / "codex-rs/utils/hia-native/build.rs",
                 root / "codex-rs/utils/hia-native/src/lib.rs",
                 root / "codex-rs/utils/hia-native/src/neuron_f32le_q24.rs",
                 hia / "joint_module_roles.json", *sorted((root / FIXTURE).iterdir())]:
        track(report, path)
    admit_outer(root, report)
    rows = cases()
    assert len(rows) == len({word for word, _ in rows}) == 279100
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(struct.pack("<I", word) for word, _ in rows))
    answer_paths = {name: command([binary], work, f"execute-{name}", report, stdin_path=input_path)
                    for name, binary in binaries.items()}
    answers = answer_paths["checked"].read_bytes()
    assert answers == answer_paths["optimized"].read_bytes(), "Rust profiles disagree"
    assert len(answers) == len(rows) * 32, "partial original output"
    authority = {}
    statuses = Counter()
    for index, (word, _) in enumerate(rows):
        version, status, value, echo = struct.unpack_from("<4Q", answers, index * 32)
        assert version == 1 and echo == word and status in (0, 1, 2)
        assert status == 0 or value == 0
        authority[word] = (status, value)
        statuses[status] += 1
    assert set(statuses) == {0, 1, 2}
    accepted = [word for word, _ in rows if authority[word][0] == 0]
    vector_rows = list(vectors(accepted))
    vector_bodies = [expected(words, authority) for _, words in vector_rows]
    report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                  original_profiles_equal=True, vector_cases=len(vector_rows),
                  vector_lengths=list(LENGTHS), original_input=track(report, input_path),
                  original_outputs={name: track(report, path) for name, path in answer_paths.items()})
    report["native_symbols"] = []
    for filename, symbol in (("neuron_f32le_q24.so", "f0"),
                             ("libcodex_hia_neuron_f32le_q24.so", "codex_hia_neuron_f32le_q24")):
        trace = work / f"{symbol}.boundaries.jsonl"
        bulk = work / f"{symbol}.observations.bin"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        attempted, verified = Counter(), Counter()
        with trace.open("x", encoding="utf-8") as transcript, bulk.open("xb") as observations:
            probe = Probe(directory / filename, symbol, transcript)
            try:
                for word, group in rows:
                    attempted[group] += 1
                    bulk_call(probe, word, expected((word,), authority), observations)
                    verified[group] += 1
                for (label, words), body in zip(vector_rows, vector_bodies):
                    probe.call(request(words), len(body), body, "vectors/" + label,
                               capacity=40 + 8 * len(words) + 17)
                for count in (1, 2, 768, 4096):
                    required = 40 + 8 * count
                    for bad in (None, 0x41000001, 0x7FC00000):
                        words = [0x3F800000] * count
                        if bad is not None:
                            words[-1] = bad
                        body = expected(words, authority)
                        for capacity in sorted({0, 1, 39, 40, required - 1, required, required + 1, required + 17}):
                            enough = capacity >= required
                            probe.call(request(words), len(body) if enough else SHORT,
                                       body if enough else None, f"capacity/{count}-{bad}-{capacity}", capacity=capacity)
                for length in (1, 8, 33):
                    for capacity in (0, 39, 40, 48, 80):
                        probe.call(request((0x7FC00000,)), INVALID, None,
                                   f"workspace/{length}-{capacity}", capacity=capacity,
                                   workspace=bytes([0x57]) * length)
                malformed_rows = list(malformed())
                for label, raw in malformed_rows:
                    for capacity in (0, 39, 40, 80, 32808):
                        probe.call(raw, INVALID, None, "malformed/" + label + f"-{capacity}", capacity=capacity)

                def concurrent(index):
                    position = index * 37 % len(vector_rows)
                    label, words = vector_rows[position]
                    body = vector_bodies[position]
                    probe.call(request(words), len(body), body, f"concurrent/{index}-{label}",
                               capacity=40 + 8 * len(words) + 9)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                transcript.flush()
                observations.flush()
                entry.update(attempted=dict(attempted + probe.counts),
                             verified=dict(verified + probe.verified),
                             boundary_transcript=identity(trace),
                             binary_observations=identity(bulk),
                             binary_observation_format="LE u64 return plus all 56 output bytes per original ordered word; tail sentinel 0x6D")
        assert attempted == verified == Counter(group for _, group in rows)
        assert probe.counts == probe.verified
        assert probe.counts["vectors"] == len(vector_rows)
        assert probe.counts["capacity"] == 96 and probe.counts["workspace"] == 15
        assert probe.counts["malformed"] == len(malformed_rows) * 5
        assert probe.counts["concurrent"] == 256
        assert entry["attempted"] == entry["verified"]
    report["passed"] = True


def main():
    if sys.flags.optimize:
        raise RuntimeError("qualification requires unoptimized Python")
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists(), "fresh output required"
    report = {"schema": "codex.hia.neuron-f32le-q24-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "full_binary32_domain_exhausted": False, "whole_owner_migrated": False,
              "default_product_dispatch_qualified": False,
              "semantic_reference": "Complete fixed-70fcd Rust converter in checked and optimized profiles; F32LE framing only in harness"}
    started, failure = time.monotonic(), None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report["error"] = f"{type(error).__name__}: {error}"
        report["passed"] = False
    finally:
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values()) for row in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            assert report["inputs_unchanged"], "qualification inputs changed"
        except BaseException as error:
            report["passed"] = False
            report["input_recheck_error"] = f"{type(error).__name__}: {error}"
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "vector_cases", "native_calls")}))


if __name__ == "__main__":
    main()
