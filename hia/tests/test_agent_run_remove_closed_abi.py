#!/usr/bin/env python3
"""Compare native removal decisions with the exact frozen original owner method."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import time

import test_agent_run_transition_abi as base

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/agent_run_start_cancel"
INPUT, OUTPUT, INVALID, SHORT = 96, 160, base.INVALID, base.SHORT


def cases():
    values = [0, 1, 7, base.U64 - 1, base.U64]
    rows = [(2, 2, phase, revision, expected, 1, 0, 0, 0, 0, 0, 0)
            for phase, revision, expected in itertools.product(range(8), values, values)]
    rows += [(2, 2, 0, 0, expected, 0, 0, 0, 0, 0, 0, 0) for expected in values]
    rng = random.Random(0x52454D4F56455255)
    for _ in range(2048):
        phase, revision = rng.randrange(8), rng.getrandbits(64)
        expected = rng.choice([revision, 0, base.U64, rng.getrandbits(64)])
        rows.append((2, 2, phase, revision, expected, 1, 0, 0, 0, 0, 0, 0))
    assert len(rows) == 2253
    return [struct.pack("<12Q", *words) for words in rows]


def original(work, rustc, rows, report):
    manifest = json.loads((FIXTURE / "manifest.json").read_bytes())
    extension = json.loads((FIXTURE / "remove_manifest.json").read_bytes())
    frozen = (FIXTURE / manifest["full_fixture"]).read_bytes()
    projection = (FIXTURE / manifest["projection"]).read_bytes()
    types = (FIXTURE / "original_types.rs").read_bytes()
    methods = (FIXTURE / extension["projection"]).read_bytes()
    assert hashlib.sha256(frozen).hexdigest() == manifest["original_sha256"] == extension["original_sha256"]
    assert hashlib.sha256(projection).hexdigest() == manifest["projection_sha256"] == extension["helper_projection_sha256"]
    assert hashlib.sha256(types).hexdigest() == manifest["types_sha256"]
    assert hashlib.sha256(methods).hexdigest() == extension["projection_sha256"]
    for row in manifest["blocks"] + extension["blocks"]:
        raw = frozen[row["start_byte"]:row["end_byte"]]
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert raw in projection or raw in types or raw in methods
    paths = [Path(__file__), Path(base.__file__), rustc, *sorted(FIXTURE.iterdir())]
    before = {str(path.resolve()): base.sha(path) for path in paths if path.is_file()}
    report["inputs"].update(before)
    binary = work / "original-remove-observer"
    argv = [str(rustc), "--edition=2024", "-C", "overflow-checks=yes",
            str(FIXTURE / "remove_observer.rs"), "-o", str(binary)]
    compiled = subprocess.run(argv, capture_output=True, timeout=60)
    (work / "compile.stdout").write_bytes(compiled.stdout)
    (work / "compile.stderr").write_bytes(compiled.stderr)
    assert compiled.returncode == 0, compiled.stderr.decode(errors="replace")
    report["original_compile_argv"] = argv
    report["original_binary_sha256_before"] = base.sha(binary)
    source, target = work / "original-input.bin", work / "original-output.bin"
    source.write_bytes(b"".join(rows))
    with source.open("rb") as inp, target.open("xb") as out, (work / "original.stderr").open("xb") as err:
        result = subprocess.run([str(binary)], stdin=inp, stdout=out, stderr=err, timeout=60)
    assert result.returncode == 0
    observed = target.read_bytes()
    assert len(observed) == 32 * len(rows)
    assert all(base.sha(path) == digest for path, digest in before.items())
    assert base.sha(binary) == report["original_binary_sha256_before"]
    answers = list(struct.iter_unpack("<4Q", observed))
    statuses = Counter(answer[0] for answer in answers)
    assert set(statuses) == {0, 2, 4, 8}
    report.update(original_executed=True, original_reference=extension, original_cases=len(rows),
                  original_status_counts=dict(statuses), original_input_sha256=base.sha(source),
                  original_output_sha256=base.sha(target))
    return answers


class Probe(base.Probe):
    def call(self, raw, code, answer, label, capacity=OUTPUT, workspace=b""):
        source, output, work = base.Guard(raw), base.Guard(b"m" * capacity), base.Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        row = {"label": label, "request_hex": raw.hex(), "capacity": capacity,
               "workspace_bytes": len(workspace), "actual_code": actual,
               "expected_code": code, "output_hex": body.hex()}
        with self.lock:
            self.stream.write(json.dumps(row, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == code, row
        source.verify(raw)
        work.verify(workspace)
        if answer is None:
            output.verify(output.data)
        else:
            words = struct.unpack("<8Q", body[:64])
            assert words[0] == 2 and words[5:] == (0, 0, 0) and body[64:OUTPUT] == raw, row
            assert words[1:5] == answer, row
            output.verify(body[:OUTPUT] + output.data[OUTPUT:])


def exercise(libraries, work, rustc, report):
    work.mkdir(parents=True, exist_ok=False)
    rows = cases()
    answers = original(work, rustc, rows, report)
    sample = struct.pack("<12Q", 2, 2, 5, 7, 7, 1, 0, 0, 0, 0, 0, 0)
    sample_index = rows.index(sample)
    malformed = [(f"length-{n}", sample[:n] + bytes(max(0, n - INPUT)))
                 for n in [*range(INPUT), INPUT + 1, INPUT + 8, OUTPUT]]
    for version, operation in [(0, 2), (1, 2), (2, 0), (2, 1), (2, 3), (3, 2), (base.U64, 2), (2, base.U64)]:
        words = list(struct.unpack("<12Q", sample)); words[:2] = [version, operation]
        malformed.append((f"namespace-{version}-{operation}", struct.pack("<12Q", *words)))
    for index, values in [(2, [8, base.U64]), (5, [2, base.U64]),
                          *[(index, [1, base.U64]) for index in range(6, 12)]]:
        for value in values:
            words = list(struct.unpack("<12Q", sample)); words[index] = value
            malformed.append((f"word-{index}-{value}", struct.pack("<12Q", *words)))
    for index in [2, 3]:
        words = [2, 2, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0]; words[index] = 1
        malformed.append((f"noncanonical-missing-{index}", struct.pack("<12Q", *words)))
    assert len(malformed) == 125
    report["native_symbols"] = []
    for library, symbol in libraries:
        report["inputs"][str(library.resolve())] = base.sha(library)
        transcript = work / (symbol + ".jsonl.gz")
        with gzip.open(transcript, "xt") as stream:
            probe = Probe(library, symbol, stream)
            for index, (raw, answer) in enumerate(zip(rows, answers, strict=True)):
                probe.call(raw, OUTPUT, answer, f"original/{index}")
            for capacity in range(OUTPUT):
                probe.call(sample, SHORT, None, f"capacity/{capacity}", capacity)
            for capacity in [OUTPUT + 1, OUTPUT + 32, OUTPUT + 97]:
                probe.call(sample, OUTPUT, answers[sample_index], f"capacity/{capacity}", capacity)
            for label, raw in malformed:
                for capacity in [0, OUTPUT - 1, OUTPUT, OUTPUT + 31]:
                    probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity)
            for size in [1, 8, 33]:
                for capacity in [0, OUTPUT - 1, OUTPUT, OUTPUT + 31]:
                    probe.call(sample, INVALID, None, f"workspace/{size}-{capacity}", capacity, b"w" * size)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(rows[chosen], OUTPUT, answers[chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        assert dict(probe.counts) == {"original": 2253, "capacity": 163, "malformed": 500,
                                     "workspace": 12, "concurrent": 256}
        report["native_symbols"].append({"library": str(library), "symbol": symbol,
            "counts": dict(probe.counts), "transcript": str(transcript), "transcript_sha256": base.sha(transcript)})
    assert all(base.sha(path) == digest for path, digest in report["inputs"].items())
    report.update(inputs_unchanged=True, passed=True,
                  native_calls=sum(sum(row["counts"].values()) for row in report["native_symbols"]))
    assert report["native_calls"] == 6368


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    report = {"schema": "codex.hia.agent-run-remove-closed-abi.v1", "passed": False, "inputs": {},
              "product_runtime_qualification": False, "skipped": 0, "retries": 0}
    started = time.monotonic()
    try:
        base.native_inputs(args.library_dir / "network_host.so", HERE.parent / "network_host.hepta", args.build_profile, report)
        contract = json.loads((HERE.parent / "agent_run_transition.buffer_contract.json").read_bytes())
        source = HERE.parent / "agent_run_transition.hepta"
        assert contract["remove_closed_run"]["source_sha256"] == base.sha(source)
        assert (contract["source_bytes"], contract["output_min_bytes"], contract["workspace_bytes"]) == (INPUT, OUTPUT, 0)
        for bound in contract["qualification_sources"]:
            path = HERE.parent.parent / bound["path"]
            content = path.read_bytes()
            assert len(content) == bound["bytes"] and base.sha(path) == bound["sha256"]
            assert hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest() == bound["git_blob"]
            report["inputs"][str(path.resolve())] = bound["sha256"]
        for name in ["agent_run_transition.hepta", "agent_run_transition.buffer_contract.json"]:
            report["inputs"][str((HERE.parent / name).resolve())] = base.sha(HERE.parent / name)
        exercise([(args.library_dir / "agent_run_transition.so", "f0"),
                  (args.library_dir / "libcodex_hia_agent_run_transition.so", "codex_hia_agent_run_transition")],
                 args.report.with_suffix(".originals"), args.rustc, report)
    finally:
        report["seconds"] = time.monotonic() - started
        args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
