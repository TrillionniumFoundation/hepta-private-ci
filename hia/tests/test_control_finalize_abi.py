#!/usr/bin/env python3
"""Whole frozen finalize Results, real two-symbol ABI and actual native caller."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import threading
import zlib

from control_finalize_cases import cases,corpus,inventory
from control_finalize_protocol import (
    SOURCE,BODY,REPLY,WORK,MAXIMUM,INVALID,SHORT,BASES,STRIDES,COUNTS,
    put,word,records,split_records,
)
from control_finalize_reply_mutations import admission_records
from control_finalize_repo import command,run,track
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
    for at,value in (
        (0,0),(0,2),(64,1),(64,(1<<64)-1),(72,1),(72,(1<<64)-1),
        (80,0),(88,0),(96,0),(104,129),(112,129),(120,129),(128,129),
        (104,1<<63),(112,(1<<64)-1),(136,5),(136,(1<<64)-1),(144,2),(152,1),
    ):
        changed=bytearray(source);put(changed,at,value);yield f"header-{at}-{value}",bytes(changed)
    for at in [736]+[base for base,count in zip(BASES,COUNTS) if word(source,count)]:
        for length in (0,129,(1<<64)-1):
            changed=bytearray(source);put(changed,at,length);yield f"ID-length-{at}-{length}",bytes(changed)
        for value in (0,32,47,127,128,255):
            changed=bytearray(source);changed[at+8]=value;yield f"ID-grammar-{at}-{value}",bytes(changed)
        length=word(source,at)
        if length<128:
            changed=bytearray(source);changed[at+8+length]=1;yield f"ID-padding-{at}",bytes(changed)
    if word(source,144):
        changed=bytearray(source);put(changed,144,0)
        yield "absent-advisory-with-nonzero-ID",bytes(changed)
    for base,stride,count_at in zip(BASES,STRIDES,COUNTS):
        count=word(source,count_at)
        if count<128:
            changed=bytearray(source);changed[base+stride*count]=1
            yield f"inactive-row-{base}",bytes(changed)

def refusals(probe,evidence,source):
    output=bytes([0x6d])*REPLY;workspace=b""
    for capacity in (0,1,7,64,REPLY-1):
        reject(probe,source,output[:capacity],workspace,SHORT,f"short-{capacity}","short-output",evidence)
    for length in (1,7,8,MAXIMUM,MAXIMUM+1):
        reject(probe,source,output,bytes([0x5a])*length,INVALID,f"work-{length}","workspace-extent",evidence)
    for length in (0,1,7,8,15,SOURCE-1,SOURCE+1,MAXIMUM+1):
        changed=(source+bytes(max(0,length-len(source))))[:length]
        reject(probe,changed,output,workspace,INVALID,f"source-{length}","source-extent",evidence)
    reject(probe,source,bytes(MAXIMUM+1),workspace,INVALID,"output-over-cap","output-extent",evidence)
    for label,changed in malformed(source):
        for capacity in (0,REPLY):
            reject(probe,changed,output[:capacity],workspace,INVALID,label+f"-{capacity}","malformed",evidence)

def execute(spec,binaries,work,report):
    values=cases();input_bytes=corpus();metadata=inventory()
    expected=spec["contract"]["corpus"]
    assert (len(values),len(input_bytes))==(expected["whole_object_cases"],expected["specification_bytes"])
    assert hashlib.sha256(input_bytes).hexdigest()==expected["specification_sha256"]
    assert hashlib.sha256(json.dumps(metadata,sort_keys=True,separators=(",",":")).encode()).hexdigest()==expected["inventory_sha256"]
    path=work/"whole-object-input.bin";path.write_bytes(input_bytes);track(report,path)
    path=work/"whole-object-cases.json";path.write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\n");track(report,path)
    answers={}
    for name,row in binaries.items():
        result=command([row["binary"]["path"],"all"],work,"original-whole-object-"+name,
                       report,spec["env"],60,stdin=work/"whole-object-input.bin")
        answers[name]=result.read_bytes()
    assert answers["checked"]==answers["optimized"],"complete original Rust profiles differ"
    packed=split_records(answers["checked"]);assert len(packed)==len(values)
    sources=[];replies=[];whole=[]
    for index,record in enumerate(packed):
        parts=split_records(record);assert len(parts)==3
        source,reply,complete=parts
        assert len(source)==SOURCE and len(reply)==REPLY
        complete_parts=split_records(complete);assert len(complete_parts)==3
        assert complete_parts[0]==source
        assert f"{index}:snapshot:".encode() in complete_parts[1]
        assert f"{index}:prepared:".encode() in complete_parts[1]
        assert f"{index}:evaluation:".encode() in complete_parts[1]
        assert f"{index}:inner:".encode() in complete_parts[2]
        assert f"{index}:public:".encode() in complete_parts[2]
        assert word(source,64)==0 and word(source,72)==0
        assert reply[64:BODY]==source
        sources.append(source);replies.append(reply);whole.append(complete)
    whole_bytes=records(whole)
    for filename,raw in (
        ("original-derived-frames.bin",records(sources)),
        ("original-derived-replies.bin",records(replies)),
        ("original-whole-results.bin",whole_bytes),
    ):
        path=work/filename;path.write_bytes(raw);track(report,path)
    status_counts=Counter(word(reply,8) for reply in replies)
    assert set(status_counts)==set(range(13)),"whole original result coverage"
    admission,admission_metadata=admission_records(values,sources,replies)
    path=work/"typed-admission-input.bin";path.write_bytes(admission);track(report,path)
    path=work/"typed-admission-cases.json";path.write_text(json.dumps(admission_metadata,indent=2)+"\n");track(report,path)
    report.update(whole_object_cases=len(values),typed_cases=len(values),original_profiles_equal=True,
        complete_original_result_sha256=hashlib.sha256(whole_bytes).hexdigest(),
        complete_original_result_bytes=len(whole_bytes),original_status_counts=dict(status_counts),
        corpus=expected,typed_admission={
            "cases":len(admission_metadata),"positive":sum(r["expected_admitted"] for r in admission_metadata),
            "negative":sum(not r["expected_admitted"] for r in admission_metadata),
            "input_sha256":hashlib.sha256(admission).hexdigest(),
            "actual_private_decoder_required":True,
        })
    evidence=Evidence(work)
    try:
        maximum=next(i for i,case in enumerate(values) if case.label=="whole-object-all-128-byte-identifiers-mode-3")
        for library in spec["libraries"]:
            probe=Probe(library,evidence)
            for case,source,reply in zip(values,sources,replies):
                compare(probe,source,reply,evidence,case.label)
            refusals(probe,evidence,sources[0])
            for extra in (0,31,MAXIMUM-REPLY):
                compare(probe,sources[maximum],replies[maximum],evidence,
                        f"full-capacity-{extra}","full-capacity",extra)
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda n:compare(probe,sources[maximum],replies[maximum],evidence,
                                               f"concurrent-max-{n}","concurrent"),range(8)))
    finally:
        report["native_calls"]=dict(evidence.counts);report["native_call_total"]=sum(evidence.counts.values())
        report["verified_native_calls"]=evidence.verified;evidence.close()
    assert report["verified_native_calls"]==report["native_call_total"]
    report["abi_buffer_bytes"]=dict(source=SOURCE,output=REPLY,workspace=WORK)
    report["original_scope"]=(
        "Every valid raw frame, all claimed/computed digest pairs and every expected result originate "
        "from complete real original Rust objects plus unchanged original hashing and full finalize. "
        "Public constructor-chain cases and explicitly labelled bounded-inner adversarial states are "
        "both compared. Both complete inner and public Results/receipts are retained; witness "
        "projection does not replace them. Nonzero authority is transport-invalid only.")
    return whole_bytes

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--library-dir",type=Path,required=True)
    parser.add_argument("--build-profile",choices=("current-locked",),required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--require-sha2-custody",action="store_true",
                        help="Refuse missing explicit original SHA2 custody before any dependency build.")
    run(parser.parse_args(),execute)

if __name__=="__main__":main()
