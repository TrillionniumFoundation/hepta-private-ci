#!/usr/bin/env python3
"""Real two-symbol LocalShadow ABI and complete original/current caller gate."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import threading
import zlib

from prompt_local_shadow_cases import cases, original_input
from prompt_local_shadow_protocol import (
    CAP, SOURCE, REPLY, WORK, FACTORS, EDGES, CONSTRAINTS, INVALID, SHORT,
    frame, answer, check_reply, put, word,
)
from prompt_local_shadow_repo import command, run, track
from test_prompt_portfolio_selection_abi import Probe, read_results


class Evidence:
    """Lossless compressed full buffers, indexed by original byte identities."""
    def __init__(self, directory):
        self.data = (directory / "native-buffers.zlib.bin").open("xb")
        self.rows = (directory / "native-calls.jsonl").open("x")
        self.index = {}
        self.lock = threading.Lock()
        self.counts = Counter()
        self.verified = 0
    def put(self, raw):
        digest = hashlib.sha256(raw).hexdigest()
        key = (len(raw), digest)
        if key not in self.index:
            packed = zlib.compress(raw, 1)
            assert zlib.decompress(packed) == raw
            self.index[key] = dict(offset=self.data.tell(), bytes=len(raw), sha256=digest,
                                   encoding="zlib", stored_bytes=len(packed),
                                   stored_sha256=hashlib.sha256(packed).hexdigest())
            self.data.write(packed)
        return self.index[key]
    def record(self, row, buffers):
        with self.lock:
            row["buffers"] = {name: self.put(raw) for name, raw in buffers.items()}
            self.rows.write(json.dumps(row, sort_keys=True) + "\n")
            self.rows.flush()
            self.data.flush()
            self.counts[row["group"]] += 1
    def checked(self):
        with self.lock:
            self.verified += 1
    def close(self):
        self.data.close()
        self.rows.close()


def compare(probe, value, expected, evidence, label=None, group="original-case", extra=32):
    source = frame(value)
    before = bytes([0x6D]) * (REPLY + extra)
    work = bytes([0x5A]) * WORK
    returned, output, _ = probe.invoke(source, before, work, label or value["label"], group,
                                       write_output=REPLY, write_work=WORK)
    check_reply(value, source, returned, output, expected)
    evidence.checked()


def reject(probe, source, output, work, expected, label, group, evidence):
    returned, after_output, after_work = probe.invoke(source, output, work, label, group,
                                                     write_output=0, write_work=0)
    assert returned == expected, (label, returned, expected)
    assert after_output == output and after_work == work
    evidence.checked()


def refusals(probe, value, evidence):
    source = frame(value)
    work = bytes([0x5A]) * WORK
    output = bytes([0x6D]) * REPLY
    for capacity in (0, 1, 7, 8, 127, 128, 384_135, 384_136, REPLY - 1):
        reject(probe, source, output[:capacity], work, SHORT,
               f"short-output-{capacity}", "short-output", evidence)
    for length in (0, 1, 7, 8, WORK - 1, WORK + 1):
        changed = bytes([0x5A]) * length
        reject(probe, source, output, changed, INVALID,
               f"wrong-workspace-extent-{length}", "workspace-extent", evidence)
    for length in (0, 1, 7, 8, 511, 512, SOURCE - 1, SOURCE + 1):
        changed = (source + b"x")[:length]
        reject(probe, changed, output, work, INVALID,
               f"wrong-source-extent-{length}", "source-extent", evidence)
    mutations = []
    for offset, number in ((0, 0), (0, 2), (8, 0), (8, 2), (56, 1), (496, 1), (504, 1),
                           (64, 0), (64, 129), (64, (1 << 64) - 1), (200, 0),
                           (FACTORS, 0), (FACTORS + 136, 129), (FACTORS + 272, 0),
                           (FACTORS + 408, 2), (FACTORS + 416, 2),
                           (EDGES, 0), (EDGES + 136, 129)):
        changed = bytearray(source)
        put(changed, offset, number)
        mutations.append((f"word-{offset}-{number}", bytes(changed)))
    for offset in (72, FACTORS + 8, FACTORS + 144, FACTORS + 280, EDGES + 8, EDGES + 144):
        for number in (0, 32, 127, 255):
            changed = bytearray(source)
            changed[offset] = number
            mutations.append((f"id-byte-{offset}-{number}", bytes(changed)))
    for offset in (72 + len(value["decision"]), 208 + len(value["baseline"]),
                   FACTORS + len(value["factors"]) * 504,
                   EDGES + len(value["edges"]) * 312, CONSTRAINTS):
        changed = bytearray(source)
        changed[offset] = 1
        mutations.append((f"padding-or-unused-{offset}", bytes(changed)))
    for label, changed in mutations:
        # Invalid framing wins over output capacity and changes neither buffer.
        for capacity in (0, REPLY):
            reject(probe, changed, output[:capacity], work, INVALID,
                   label + f"-capacity-{capacity}", "malformed", evidence)


def constraint_refusals(probe, value, evidence):
    source = frame(value)
    for offset, number in ((CONSTRAINTS, 2), (CONSTRAINTS + 8, 0), (CONSTRAINTS + 144, 129)):
        changed = bytearray(source)
        put(changed, offset, number)
        reject(probe, bytes(changed), bytes([0x6D]) * REPLY, bytes([0x5A]) * WORK,
               INVALID, f"constraint-word-{offset}-{number}", "constraint-framing", evidence)


def scalar_supplements(probe, empty, evidence):
    initial = frame(empty)
    output = bytes([0x6D]) * REPLY
    work = bytes([0x5A]) * WORK
    rows = [
        (16, (1 << 64) - 1, 1), (16, 128, 2), (16, 1 << 63, 2),
        (24, 17, 3), (24, (1 << 64) - 1, 3),
        (32, 513, 4), (32, (1 << 64) - 1, 4),
        (40, 513, 5), (40, (1 << 64) - 1, 5),
        (48, 1_000_001, 6), (48, (1 << 64) - 1, 6),
    ]
    for offset, value, expected in rows:
        changed = bytearray(initial)
        put(changed, offset, value)
        returned, after, _ = probe.invoke(bytes(changed), output, work,
                                          f"scalar-header-{offset}-{value}", "raw-scalar-supplement",
                                          write_output=REPLY, write_work=WORK)
        assert returned == REPLY and word(after, 16) == expected
        assert after[128:384_136] == bytes(changed)
        assert after[24:72] == bytes(48)
        assert word(after, 120) == 0 and after[384_136:] == bytes(REPLY - 384_136)
        evidence.checked()
        # The prefix-oversize canonical transport body must be entirely zero.
        changed[512] = 1
        reject(probe, bytes(changed), output, work, INVALID,
               f"oversize-with-nonzero-body-{offset}-{value}", "prefix-framing", evidence)


def execute(spec, binaries, work, report):
    values = cases()
    generated = []
    with (work / "original-input.bin").open("xb") as stream:
        for value in values:
            raw = original_input(value)
            generated.append(dict(label=value["label"], offset=stream.tell(), bytes=len(raw),
                                  sha256=hashlib.sha256(raw).hexdigest()))
            stream.write(struct.pack("<Q", len(raw)) + raw)
    (work / "cases.json").write_text(json.dumps(generated, indent=2, sort_keys=True) + "\n")
    track(report, work / "original-input.bin")
    track(report, work / "cases.json")
    answers = {}
    for name, row in binaries.items():
        output = command([row["binary"]["path"]], work, "original-run-" + name,
                         report, spec["env"], 60, stdin=work / "original-input.bin")
        answers[name] = output.read_bytes()
    assert answers["checked"] == answers["optimized"], "original Rust profiles differ"
    results = read_results(answers["checked"])
    assert len(results) == len(values)
    expected = [answer(raw) for raw in results]
    report["typed_cases"] = len(values)
    report["complete_original_result_sha256"] = hashlib.sha256(answers["checked"]).hexdigest()
    report["complete_original_result_bytes"] = len(answers["checked"])
    evidence = Evidence(work)
    try:
        for library in spec["libraries"]:
            probe = Probe(library, evidence)
            for value, result in zip(values, expected):
                compare(probe, value, result, evidence)
            base = values[0]
            refusals(probe, base, evidence)
            constraint_case = next(row for row in values if row["label"] == "constraint-kind-0")
            constraint_refusals(probe, constraint_case, evidence)
            empty = next(row for row in values if row["label"] == "empty-zero-limit")
            scalar_supplements(probe, empty, evidence)
            for label in ("full-127-single-factor", "full-32-496-16-selected", "pair-count-512", "constraint-count-512"):
                index = next(i for i, row in enumerate(values) if row["label"] == label)
                for extra in (0, 17, CAP - REPLY):
                    compare(probe, values[index], expected[index], evidence,
                            label + f"-output-tail-{extra}", "full-capacity", extra=extra)
            # Distinct independent buffers on one immutable loaded native image.
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda index: compare(probe, base, expected[0], evidence,
                                                     f"concurrent-{index}", "concurrent"), range(8)))
    finally:
        report["native_calls"] = dict(evidence.counts)
        report["native_call_total"] = sum(evidence.counts.values())
        report["verified_native_calls"] = evidence.verified
        evidence.close()
    assert report["verified_native_calls"] == report["native_call_total"]
    report["raw_scalar_supplements_scope"] = (
        "Full u64 scalar headers, including non-allocatable Vec lengths, exercise literal original prefix decisions. "
        "They are separately labelled, are not counted among the executed original Rust Vec cases, and do not shrink the owner domain.")
    report["abi_buffer_bytes"] = dict(source=SOURCE, output=REPLY, workspace=WORK)
    return answers["checked"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    run(parser.parse_args(), execute)


if __name__ == "__main__":
    main()
