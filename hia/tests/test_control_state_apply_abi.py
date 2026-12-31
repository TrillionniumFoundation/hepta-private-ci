#!/usr/bin/env python3
"""Execute complete original apply Results, both native exports, and the real typed caller."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import threading
import zlib

from control_state_apply_cases import whole_cases, CORPUS_COUNTS
from control_state_apply_protocol import request, split_replies, REQUEST_BYTES, REPLY_BYTES, WORKSPACE_BYTES
from control_state_apply_reply_mutations import admission_records
from control_state_apply_repo import command, run, track
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity

CAP = 1048576
INVALID = (1 << 32) - 1
SHORT = INVALID - 1

def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]

def put(data, offset, value):
    struct.pack_into("<Q", data, offset, value)

class Evidence:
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

def compare(probe, source, expected, evidence, label, group="original-whole-object",
            extra=17, fill=0x5A):
    assert len(source) == REQUEST_BYTES and len(expected) == REPLY_BYTES
    output = bytes([0x6D]) * (REPLY_BYTES + extra)
    workspace = bytes([fill]) * WORKSPACE_BYTES
    success = word(expected, 8) == 0
    returned, after, work = probe.invoke(source, output, workspace, label, group,
        write_output=REPLY_BYTES, write_work=WORKSPACE_BYTES if success else 0)
    assert returned == REPLY_BYTES and after[:REPLY_BYTES] == expected, (label, returned)
    if success:
        assert work[128:320] == workspace[128:320], "unused workspace gap changed"
    else:
        assert work == workspace, "semantic error wrote workspace"
    evidence.checked()
    return after[:REPLY_BYTES]

def reject(probe, source, output, workspace, expected, label, group, evidence):
    if max(map(len, (source, output, workspace))) > CAP:
        returned, after, work = invoke_over_capacity(probe, source, output, workspace, label, group)
    else:
        returned, after, work = probe.invoke(source, output, workspace, label, group,
                                             write_output=0, write_work=0)
    assert returned == expected and after == output and work == workspace, (label, returned, expected)
    evidence.checked()

def malformed(source):
    for offset, value in ((0, 0), (0, 2), (0, (1 << 64) - 1), (8, 0), (32, 0),
                          (24, 4), (24, 1 << 32), (24, (1 << 64) - 1),
                          (48, 4), (48, 1 << 32), (48, (1 << 64) - 1),
                          (56, 0), (56, 129), (56, (1 << 64) - 1)):
        changed = bytearray(source)
        put(changed, offset, value)
        yield f"header-{offset}-{value}", bytes(changed)
    for value in (0, 32, 47, 92, 127, 128, 255):
        changed = bytearray(source)
        changed[128] = value
        yield "invalid-id-byte-" + str(value), bytes(changed)
    for offset in range(128 + word(source, 56), REQUEST_BYTES):
        changed = bytearray(source)
        changed[offset] = 1
        yield "padding-" + str(offset), bytes(changed)

def refusals(probe, evidence, source, replies, sources):
    output = bytes([0x6D]) * REPLY_BYTES
    workspace = bytes([0x5A]) * WORKSPACE_BYTES
    for capacity in range(REPLY_BYTES):
        reject(probe, source, output[:capacity], workspace, SHORT,
               f"short-{capacity}", "short-output", evidence)
    for length in (*range(WORKSPACE_BYTES), WORKSPACE_BYTES + 1, CAP, CAP + 1):
        for capacity in (0, REPLY_BYTES):
            reject(probe, source, output[:capacity], bytes([0x5A]) * length, INVALID,
                   f"work-{length}-{capacity}", "workspace-extent", evidence)
    for length in (*range(REQUEST_BYTES), REQUEST_BYTES + 1, REQUEST_BYTES + 8, CAP + 1):
        changed = (source + bytes(max(0, length - len(source))))[:length]
        for capacity in (0, REPLY_BYTES):
            reject(probe, changed, output[:capacity], workspace, INVALID,
                   f"source-{length}-{capacity}", "source-extent", evidence)
    reject(probe, source, bytes(CAP + 1), workspace, INVALID,
           "output-over-cap", "output-extent", evidence)
    for label, changed in malformed(source):
        for capacity in (0, REPLY_BYTES):
            reject(probe, changed, output[:capacity], workspace, INVALID,
                   label + f"-{capacity}", "malformed", evidence)
    widest = next(s for s in sources if word(s, 56) == 128)
    for offset in range(128, 256):
        changed = bytearray(widest)
        changed[offset] = 47
        reject(probe, bytes(changed), output, workspace, INVALID,
               "widest-id-byte-" + str(offset), "widest-id-grammar", evidence)
    errors = {}
    for index, reply in enumerate(replies):
        status = word(reply, 8)
        if status:
            errors.setdefault(status, index)
    assert set(errors) == set(range(1, 8))
    for status, index in errors.items():
        for capacity in (0, REPLY_BYTES - 1):
            reject(probe, sources[index], output[:capacity], workspace, SHORT,
                   f"error-{status}-short-{capacity}", "capacity-before-domain", evidence)

def execute(spec, binaries, work, report):
    cases = whole_cases()
    sources = [request(case) for case in cases]
    input_bytes = b"".join(sources)
    inventory = [dict(index=i, label=case["label"], group=case["group"],
                      request_bytes=len(source), request_sha256=hashlib.sha256(source).hexdigest())
                 for i, (case, source) in enumerate(zip(cases, sources))]
    expected_corpus = spec["contract"]["corpus"]
    assert (len(cases), len(input_bytes)) == (
        expected_corpus["whole_object_cases"], expected_corpus["specification_bytes"])
    assert hashlib.sha256(input_bytes).hexdigest() == expected_corpus["specification_sha256"]
    assert hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == expected_corpus["inventory_sha256"]
    assert dict(Counter(case["group"] for case in cases)) == CORPUS_COUNTS
    for filename, raw in (("whole-object-input.bin", input_bytes),
                          ("whole-object-cases.json", (json.dumps(inventory, indent=2) + "\n").encode())):
        path = work / filename
        path.write_bytes(raw)
        track(report, path)
    answers = {}
    for name, row in binaries.items():
        result = command([row["binary"]["path"], "whole"], work, "original-whole-object-" + name,
                         report, spec["env"], 60, stdin=work / "whole-object-input.bin")
        answers[name] = result.read_bytes()
    assert answers["checked"] == answers["optimized"], "complete original Rust profiles differ"
    replies = split_replies(answers["checked"])
    assert len(replies) == len(cases)
    for source, reply in zip(sources, replies):
        assert word(reply, 0) == 1 and word(reply, 8) in range(8)
        assert reply[288:576] == source
        if word(reply, 8):
            assert reply[16:288] == bytes(272)
    statuses = Counter(word(reply, 8) for reply in replies)
    assert set(statuses) == set(range(8)), "complete original first-error coverage"
    path = work / "original-whole-results.bin"
    path.write_bytes(answers["checked"])
    track(report, path)
    report.update(whole_object_cases=len(cases), typed_cases=len(cases), raw_frame_cases=len(cases),
        original_profiles_equal=True, original_rust_oracle_executed=True,
        complete_original_result_sha256=hashlib.sha256(answers["checked"]).hexdigest(),
        complete_original_result_bytes=len(answers["checked"]),
        original_status_counts=dict(statuses), original_group_counts=dict(CORPUS_COUNTS),
        corpus=expected_corpus)

    evidence = Evidence(work)
    actual_replies = None
    try:
        for library in spec["libraries"]:
            probe = Probe(library, evidence)
            observed = [compare(probe, source, reply, evidence, case["label"])
                        for case, source, reply in zip(cases, sources, replies)]
            assert observed == replies
            if actual_replies is None:
                actual_replies = observed
            success = next(i for i, reply in enumerate(replies) if word(reply, 8) == 0)
            refusals(probe, evidence, sources[success], replies, sources)
            widest = next(i for i, source in enumerate(sources)
                          if word(source, 56) == 128 and word(replies[i], 8) == 0)
            error = next(i for i, reply in enumerate(replies) if word(reply, 8) != 0)
            for index in (success, widest, error):
                for extra in (0, 31, CAP - REPLY_BYTES):
                    for fill in (0, 0xFF):
                        compare(probe, sources[index], replies[index], evidence,
                                f"full-capacity-{index}-{extra}-{fill}", "full-capacity", extra, fill)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(lambda n: compare(probe, sources[n * 71 % len(cases)],
                    replies[n * 71 % len(cases)], evidence, f"concurrent-{n}", "concurrent"),
                    range(256)))
    finally:
        report["native_calls"] = dict(evidence.counts)
        report["native_call_total"] = sum(evidence.counts.values())
        report["verified_native_calls"] = evidence.verified
        evidence.close()
    assert report["verified_native_calls"] == report["native_call_total"]
    assert actual_replies is not None
    actual_bytes = b"".join(actual_replies)
    assert actual_bytes == answers["checked"]
    path = work / "actual-native-replies-for-admission.bin"
    path.write_bytes(actual_bytes)
    native_reply_row = track(report, path)
    admission, metadata = admission_records(cases, sources, actual_replies)
    for filename, raw in (("typed-admission-input.bin", admission),
                          ("typed-admission-cases.json", (json.dumps(metadata, indent=2) + "\n").encode())):
        path = work / filename
        path.write_bytes(raw)
        track(report, path)
    report["typed_admission"] = dict(cases=len(metadata),
        positive=sum(row["expected_admitted"] for row in metadata),
        negative=sum(not row["expected_admitted"] for row in metadata),
        input_sha256=hashlib.sha256(admission).hexdigest(),
        actual_private_decoder_required=True, original_native_reply_material=native_reply_row)
    report["abi_buffer_bytes"] = dict(source=REQUEST_BYTES, output=REPLY_BYTES, workspace=WORKSPACE_BYTES)
    report["original_scope"] = (
        "All expected complete state/receipt/error Results originate in the unchanged original "
        "apply, transition, digest_state and real primitive types. Full-u64 revisions/epochs, all "
        "typed StableId lengths, every original first error and complete native digest are compared. "
        "Malformed raw frames, all short output capacities and all shorter workspaces preserve "
        "buffers; semantic failures preserve workspace. Mutations use actual native replies and "
        "the production decoder, including each digest byte and coordinated state/receipt changes. "
        "No full owner, downstream invocation, deployment or authority qualification is inferred.")
    return answers["checked"]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--require-sha2-custody", action="store_true",
                        help="Refuse missing original SHA2 custody before dependency compilation.")
    run(parser.parse_args(), execute)

if __name__ == "__main__":
    main()
