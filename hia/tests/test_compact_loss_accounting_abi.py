#!/usr/bin/env python3
"""Compare complete original compaction reports, both native exports and actual typed callers."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import threading
import zlib

from compact_loss_accounting_cases import cases, corpus, inventory
from compact_loss_accounting_protocol import SOURCE, REPLY, WORK, MAXIMUM, INVALID, SHORT, put, word, records, split_records
from compact_loss_accounting_reply_mutations import admission_records
from compact_loss_accounting_repo import command, run, track
from test_prompt_portfolio_selection_abi import Probe
from borrowed_over_capacity_probe import invoke_over_capacity

class Evidence:
    def __init__(self,directory):
        self.data=(directory/"native-buffers.zlib.bin").open("xb")
        self.rows=(directory/"native-calls.jsonl").open("x")
        self.index={};self.lock=threading.Lock();self.counts=Counter();self.verified=0
    def put(self,raw):
        digest=hashlib.sha256(raw).hexdigest();key=(len(raw),digest)
        if key not in self.index:
            packed=zlib.compress(raw,1);assert zlib.decompress(packed)==raw
            self.index[key]=dict(offset=self.data.tell(),bytes=len(raw),sha256=digest,
                encoding="zlib",stored_bytes=len(packed),stored_sha256=hashlib.sha256(packed).hexdigest())
            self.data.write(packed)
        return self.index[key]
    def record(self,row,buffers):
        with self.lock:
            row["buffers"]={name:self.put(raw) for name,raw in buffers.items()}
            self.rows.write(json.dumps(row,sort_keys=True)+"\n");self.rows.flush();self.data.flush()
            self.counts[row["group"]]+=1
    def checked(self):
        with self.lock:self.verified+=1
    def close(self):self.data.close();self.rows.close()


def compare(probe,source,expected,evidence,label,group="original-whole-object",extra=17):
    assert len(source)==SOURCE and len(expected)==REPLY
    output=bytes([0x6d])*(REPLY+extra);workspace=b""
    returned,after,work=probe.invoke(source,output,workspace,label,group,write_output=REPLY,write_work=0)
    assert returned==REPLY and after[:REPLY]==expected and work==b"",(label,returned)
    evidence.checked()

def reject(probe,source,output,workspace,expected,label,group,evidence):
    if max(map(len,(source,output,workspace)))>MAXIMUM:
        returned,after,work=invoke_over_capacity(probe,source,output,workspace,label,group)
    else:
        returned,after,work=probe.invoke(source,output,workspace,label,group,write_output=0,write_work=0)
    assert returned==expected and after==output and work==workspace,(label,returned,expected)
    evidence.checked()

def malformed(source):
    for at, value in ((0, 0), (0, 2), (0, (1 << 64) - 1),
                      (8, 2), (8, 1 << 32), (8, (1 << 64) - 1)):
        changed = bytearray(source)
        put(changed, at, value)
        yield f"header-{at}-{value}", bytes(changed)
    if word(source, 8) == 0:
        for at in range(80, 128, 8):
            for value in (1, (1 << 64) - 1):
                changed = bytearray(source)
                put(changed, at, value)
                yield f"legacy-unused-{at}-{value}", bytes(changed)

def refusals(probe, evidence, source):
    output = bytes([0x6d]) * REPLY
    for capacity in range(REPLY):
        reject(probe, source, output[:capacity], b"", SHORT,
               f"short-{capacity}", "short-output", evidence)
    for length in (1, 7, 8, MAXIMUM, MAXIMUM + 1):
        for capacity in (0, REPLY):
            reject(probe, source, output[:capacity], bytes([0x5a]) * length, INVALID,
                   f"work-{length}-{capacity}", "workspace-extent", evidence)
    for length in (*range(SOURCE), SOURCE + 1, SOURCE + 8, MAXIMUM + 1):
        changed = (source + bytes(max(0, length - len(source))))[:length]
        for capacity in (0, REPLY):
            reject(probe, changed, output[:capacity], b"", INVALID,
                   f"source-{length}-{capacity}", "source-extent", evidence)
    reject(probe, source, bytes(MAXIMUM + 1), b"", INVALID,
           "output-over-cap", "output-extent", evidence)
    for label, changed in malformed(source):
        for capacity in (0, REPLY):
            reject(probe, changed, output[:capacity], b"", INVALID,
                   label + f"-{capacity}", "malformed", evidence)

def execute(spec, binaries, work, report):
    values, input_bytes, metadata = cases(), corpus(), inventory()
    expected = spec["contract"]["corpus"]
    assert (len(values), len(input_bytes)) == (expected["whole_object_cases"], expected["specification_bytes"])
    assert hashlib.sha256(input_bytes).hexdigest() == expected["specification_sha256"]
    assert hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == expected["inventory_sha256"]
    path = work / "whole-object-input.bin"
    path.write_bytes(input_bytes)
    track(report, path)
    path = work / "whole-object-cases.json"
    path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    track(report, path)
    answers = {}
    for name, row in binaries.items():
        result = command([row["binary"]["path"], "all"], work, "original-whole-object-" + name,
                         report, spec["env"], 60, stdin=work / "whole-object-input.bin")
        answers[name] = result.read_bytes()
    assert answers["checked"] == answers["optimized"], "complete original Rust profiles differ"
    packed = split_records(answers["checked"])
    assert len(packed) == len(values)
    sources, replies, whole = [], [], []
    for index, record in enumerate(packed):
        parts = split_records(record)
        assert len(parts) == 3
        source, reply, complete = parts
        assert source == values[index].frame() and len(reply) == REPLY
        assert word(reply, 0) == 1 and word(reply, 8) in (0, 1, 2)
        assert reply[16:144] == source and reply[144:] == bytes(16)
        assert complete.startswith(f"{index}:CompactionLossReportV2 ".encode())
        sources.append(source)
        replies.append(reply)
        whole.append(complete)
    whole_bytes = records(whole)
    assert any(b':Err(DigestMismatch("loss_report"))' in row for row in whole)
    for filename, raw in (
        ("original-derived-frames.bin", records(sources)),
        ("original-derived-replies.bin", records(replies)),
        ("original-whole-results.bin", whole_bytes),
    ):
        path = work / filename
        path.write_bytes(raw)
        track(report, path)
    status_counts = Counter(word(reply, 8) for reply in replies)
    assert set(status_counts) == {0, 1, 2}, "whole original numeric-result coverage"
    admission, admission_metadata = admission_records(values, sources, replies)
    path = work / "typed-admission-input.bin"
    path.write_bytes(admission)
    track(report, path)
    path = work / "typed-admission-cases.json"
    path.write_text(json.dumps(admission_metadata, indent=2) + "\n")
    track(report, path)
    report.update(whole_object_cases=len(values), typed_cases=len(values), original_profiles_equal=True,
        original_rust_oracle_executed=True,
        complete_original_result_sha256=hashlib.sha256(whole_bytes).hexdigest(),
        complete_original_result_bytes=len(whole_bytes), original_status_counts=dict(status_counts),
        original_profile_counts={str(p): sum(v.profile == p for v in values) for p in (0, 1)},
        changed_digest_cases=sum(v.tamper_digest for v in values),
        corpus=expected, typed_admission={
            "cases": len(admission_metadata),
            "positive": sum(r["expected_admitted"] for r in admission_metadata),
            "negative": sum(not r["expected_admitted"] for r in admission_metadata),
            "input_sha256": hashlib.sha256(admission).hexdigest(),
            "actual_private_decoder_required": True,
        })
    evidence = Evidence(work)
    try:
        for library in spec["libraries"]:
            probe = Probe(library, evidence)
            for case, source, reply in zip(values, sources, replies):
                compare(probe, source, reply, evidence, case.label)
            refusals(probe, evidence, sources[0])
            durable = next(i for i, case in enumerate(values) if case.profile == 1)
            for label, changed in malformed(sources[durable]):
                for capacity in (0, REPLY):
                    reject(probe, changed, bytes([0x6d]) * capacity, b"", INVALID,
                           label + f"-durable-{capacity}", "malformed-durable", evidence)
            for index in (0, durable):
                for extra in (0, 31, MAXIMUM - REPLY):
                    compare(probe, sources[index], replies[index], evidence,
                            f"full-capacity-{index}-{extra}", "full-capacity", extra)
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(lambda n: compare(
                    probe, sources[n * 71 % len(values)], replies[n * 71 % len(values)],
                    evidence, f"concurrent-{n}", "concurrent"), range(256)))
    finally:
        report["native_calls"] = dict(evidence.counts)
        report["native_call_total"] = sum(evidence.counts.values())
        report["verified_native_calls"] = evidence.verified
        evidence.close()
    assert report["verified_native_calls"] == report["native_call_total"]
    report["abi_buffer_bytes"] = dict(source=SOURCE, output=REPLY, workspace=WORK)
    report["original_scope"] = (
        "Every expected numeric status and complete validation Result comes from the original "
        "whole legacy/durable report and unchanged original digest calculation. Full-u64 arithmetic, "
        "error priority and original protected-count semantics are retained. Typed admission rejects "
        "all other known statuses for every case, unknown statuses, source/echo and reserved pollution. "
        "No full owner or product execution is inferred.")
    return whole_bytes

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--require-sha2-custody", action="store_true",
                        help="Refuse missing explicit original SHA2 custody before dependency compilation.")
    run(parser.parse_args(), execute)

if __name__ == "__main__":
    main()
