#!/usr/bin/env python3
"""Two-symbol control planner ABI, original Rust and complete real typed caller."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import threading
import zlib

from control_prepare_plan_cases import raw_cases, plans
from control_prepare_plan_protocol import (
    INPUT, OUTPUT, WORK, MAXIMUM, INVALID, SHORT, prefix, candidate,
    reservations, feasibility, put, word, records, split_records,
)
from control_prepare_plan_repo import command, run, track
from test_prompt_portfolio_selection_abi import Probe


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


def compare(probe,source,expected,evidence,label,group="original-frame",extra=17):
    operation=word(source,8);size=OUTPUT[operation]
    assert len(source)==INPUT[operation] and len(expected)==size
    before=bytes([0x6d])*(size+extra);workspace=bytes([0x5a])*WORK
    returned,after,_=probe.invoke(source,before,workspace,label,group,write_output=size,write_work=WORK)
    assert returned==size and after[:size]==expected,(label,returned,size)
    evidence.checked()


def reject(probe,source,output,workspace,expected,label,group,evidence):
    returned,after,work=probe.invoke(source,output,workspace,label,group,write_output=0,write_work=0)
    assert returned==expected and after==output and work==workspace,(label,returned,expected)
    evidence.checked()


def malformed(source):
    op=word(source,8)
    for at,value in ((0,0),(0,2),(8,4),(8,(1<<64)-1)):
        changed=bytearray(source);put(changed,at,value);yield f"header-{at}-{value}",bytes(changed)
    at={0:56,1:24,2:24,3:32}[op]
    changed=bytearray(source);put(changed,at,2);yield "reserved-or-presence",bytes(changed)
    starts={0:(128,),1:(64,368,4976,11376),2:(64,),3:(64,4672,4816)}[op]
    for at in starts:
        for value in (0,129,(1<<64)-1):
            changed=bytearray(source);put(changed,at,value);yield f"id-length-{at}-{value}",bytes(changed)
        for value in (0,32,47,127,128,255):
            changed=bytearray(source);changed[at+8]=value;yield f"id-grammar-{at}-{value}",bytes(changed)
        changed=bytearray(source);changed[at+8+word(source,at)]=1;yield f"id-padding-{at}",bytes(changed)
    changed=bytearray(source);changed[-1]=1;yield "inactive-tail",bytes(changed)
    if op==0:
        changed=bytearray(source);put(changed,40,129);yield "oversized-count-nonzero-body",bytes(changed)
    if op==1:
        for at,value in ((16,128),(56,33),(504,3),(32,33),(40,65),(48,33)):
            changed=bytearray(source);put(changed,at,value);yield f"candidate-shape-{at}",bytes(changed)
        yield "candidate-previous-order",candidate("a",previous="z")
    if op==2:
        for value in (0,33,(1<<64)-1):
            changed=bytearray(source);put(changed,16,value);yield f"reservation-count-{value}",bytes(changed)
    if op==3:
        for at,value in ((16,0),(16,129),(16,(1<<64)-1),(24,0),(24,33),(24,(1<<64)-1),(4808,33)):
            changed=bytearray(source);put(changed,at,value);yield f"sealed-count-{at}-{value}",bytes(changed)
        for at in (200,4952):
            changed=bytearray(source);put(changed,at,1<<63);yield f"negative-sealed-value-{at}",bytes(changed)
        changed=bytearray(source);start=4672;width=4752
        changed[start:start+width],changed[start+width:start+2*width]=source[start+width:start+2*width],source[start:start+width]
        yield "candidate-order",bytes(changed)
        yield "duplicate-cost-axis",feasibility((("abstain",(("cpu",0),("cpu",0))),),(("cpu",1),))

def refusals(probe,source,evidence):
    op=word(source,8);size=OUTPUT[op];output=bytes([0x6d])*size;workspace=bytes([0x5a])*WORK
    for capacity in (0,1,7,64,size-1):
        reject(probe,source,output[:capacity],workspace,SHORT,f"short-{op}-{capacity}","short-output",evidence)
    for length in (0,1,WORK-1,WORK+1,MAXIMUM):
        reject(probe,source,output,bytes([0x5a])*length,INVALID,f"workspace-{op}-{length}","workspace-extent",evidence)
    for length in (0,1,7,8,15,len(source)-1,len(source)+1):
        changed=(source+b"x")[:length]
        reject(probe,changed,output,workspace,INVALID,f"source-{op}-{length}","source-extent",evidence)
    for label,changed in malformed(source):
        for capacity in (0,size):
            reject(probe,changed,output[:capacity],workspace,INVALID,
                   f"malformed-{op}-{label}-{capacity}","malformed",evidence)


def inventory(rows):
    return [{"label":label,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} for label,raw in rows]


def execute(spec,binaries,work,report):
    raw=raw_cases();typed=plans()
    input_frames=records([value for _,value in raw]);input_plans=records([value for _,value in typed])
    inventories={"raw":inventory(raw),"plans":inventory(typed)}
    expected=spec["contract"]["corpus"]
    assert (len(raw),len(typed),len(input_frames),len(input_plans))==(
        expected["raw_cases"],expected["plan_cases"],expected["raw_input_bytes"],expected["plan_input_bytes"])
    assert hashlib.sha256(input_frames).hexdigest()==expected["raw_input_sha256"]
    assert hashlib.sha256(input_plans).hexdigest()==expected["plan_input_sha256"]
    assert hashlib.sha256(json.dumps(inventories,sort_keys=True,separators=(",",":")).encode()).hexdigest()==expected["inventory_sha256"]
    for name,value in (("frame-input.bin",input_frames),("plan-input.bin",input_plans)):
        path=work/name;path.write_bytes(value);track(report,path)
    path=work/"cases.json";path.write_text(json.dumps(inventories,indent=2,sort_keys=True)+"\n");track(report,path)
    frame_answers={};plan_answers={}
    for name,row in binaries.items():
        for mode,filename,result in (("frames","frame-input.bin",frame_answers),("plans","plan-input.bin",plan_answers)):
            output=command([row["binary"]["path"],mode],work,"original-"+mode+"-"+name,
                           report,spec["env"],60,stdin=work/filename)
            result[name]=output.read_bytes()
    assert frame_answers["checked"]==frame_answers["optimized"],"original frame profiles differ"
    assert plan_answers["checked"]==plan_answers["optimized"],"original full-plan profiles differ"
    answers=split_records(frame_answers["checked"]);assert len(answers)==len(raw)
    report.update(raw_frame_cases=len(raw),typed_cases=len(typed),
                  original_profiles_equal=True,complete_original_plan_result_sha256=hashlib.sha256(plan_answers["checked"]).hexdigest(),
                  complete_original_plan_result_bytes=len(plan_answers["checked"]),corpus=expected)
    evidence=Evidence(work)
    try:
        for library in spec["libraries"]:
            probe=Probe(library,evidence)
            for (label,source),answer in zip(raw,answers):
                compare(probe,source,answer,evidence,label)
            for source in (prefix(),candidate(),reservations(),feasibility()):
                refusals(probe,source,evidence)
            for op in range(4):
                index=max((i for i,(_,source) in enumerate(raw) if word(source,8)==op),
                          key=lambda i:sum(value!=0 for value in raw[i][1]))
                label,source=raw[index]
                for extra in (0,31,MAXIMUM-OUTPUT[op]):
                    compare(probe,source,answers[index],evidence,
                            label+f"-tail-{extra}","full-capacity",extra=extra)
            index=next(i for i,(label,_) in enumerate(raw) if label=="maximum-frame-full-ID")
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda n:compare(probe,raw[index][1],answers[index],evidence,
                                               f"concurrent-max-{n}","concurrent"),range(8)))
    finally:
        report["native_calls"]=dict(evidence.counts)
        report["native_call_total"]=sum(evidence.counts.values())
        report["verified_native_calls"]=evidence.verified;evidence.close()
    assert report["verified_native_calls"]==report["native_call_total"]
    report["abi_buffer_bytes"]=dict(source=list(INPUT),output=list(OUTPUT),workspace=WORK)
    report["raw_scalar_scope"]="Count-only original prefix statements cover full usize64 without allocating enormous Vecs; complete original objects are compared separately."
    return plan_answers["checked"]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--library-dir",type=Path,required=True)
    parser.add_argument("--build-profile",choices=("current-locked",),required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    run(parser.parse_args(),execute)


if __name__=="__main__":main()
