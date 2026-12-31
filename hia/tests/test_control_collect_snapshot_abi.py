#!/usr/bin/env python3
"""Real two-symbol snapshot ABI and complete frozen Rust object comparison."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import threading
import zlib
from control_collect_snapshot_cases import raw_cases,snapshots,base
from control_collect_snapshot_protocol import SOURCE,BODY,REPLY,WORK,MAXIMUM,INVALID,SHORT,REQUIRED,OWNERS,frame,put,word,records,split_records
from control_collect_snapshot_repo import command,run,track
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


def compare(probe,source,expected,evidence,label,group="original-frame",extra=17):
    assert len(source)==SOURCE and len(expected)==REPLY
    output=bytes([0x6d])*(REPLY+extra);workspace=bytes([0x5a])*WORK
    returned,after,_=probe.invoke(source,output,workspace,label,group,write_output=REPLY,write_work=WORK)
    assert returned==REPLY and after[:REPLY]==expected,(label,returned)
    evidence.checked()

def reject(probe,source,output,workspace,expected,label,group,evidence):
    if max(map(len,(source,output,workspace)))>MAXIMUM:
        returned,after,work=invoke_over_capacity(probe,source,output,workspace,label,group)
    else:
        returned,after,work=probe.invoke(source,output,workspace,label,group,write_output=0,write_work=0)
    assert returned==expected and after==output and work==workspace,(label,returned,expected)
    evidence.checked()

def malformed(source):
    for at,value in ((0,0),(0,2),(8,2),(8,(1<<64)-1),(64,0)):
        changed=bytearray(source);put(changed,at,value);yield f"header-{at}-{value}",bytes(changed)
    for at in (REQUIRED,REQUIRED+136,OWNERS,OWNERS+304):
        for length in (0,129,(1<<64)-1):
            changed=bytearray(source);put(changed,at,length);yield f"id-length-{at}-{length}",bytes(changed)
        for value in (0,32,47,127,128,255):
            changed=bytearray(source);changed[at+8]=value;yield f"id-grammar-{at}-{value}",bytes(changed)
        changed=bytearray(source);changed[at+8+word(source,at)]=1;yield f"id-padding-{at}",bytes(changed)
    for at in (OWNERS+136,OWNERS+176,OWNERS+304+136,OWNERS+304+176):
        changed=bytearray(source);put(changed,at,0);yield f"zero-revision-or-generation-{at}",bytes(changed)
    for tag in (3,(1<<64)-1):
        changed=bytearray(source);put(changed,OWNERS+232,tag);yield f"readiness-{tag}",bytes(changed)
    for at in (16,24):
        changed=bytearray(source);put(changed,at,33);yield f"oversized-count-nonzero-rows-{at}",bytes(changed)
    for at in (REQUIRED+136*3,OWNERS+304*3,SOURCE-1):
        changed=bytearray(source);changed[at]=1;yield f"inactive-row-{at}",bytes(changed)

def refusals(probe,evidence):
    source=frame(base());output=bytes([0x6d])*REPLY;workspace=bytes([0x5a])*WORK
    for capacity in (0,1,7,64,REPLY-1):
        reject(probe,source,output[:capacity],workspace,SHORT,f"short-{capacity}","short-output",evidence)
    for length in (0,1,WORK-1,WORK+1,MAXIMUM,MAXIMUM+1):
        reject(probe,source,output,bytes([0x5a])*length,INVALID,f"work-{length}","workspace-extent",evidence)
    for length in (0,1,7,8,15,SOURCE-1,SOURCE+1,MAXIMUM+1):
        changed=(source+bytes(max(0,length-len(source))))[:length]
        reject(probe,changed,output,workspace,INVALID,f"source-{length}","source-extent",evidence)
    reject(probe,source,bytes(MAXIMUM+1),workspace,INVALID,"output-over-cap","output-extent",evidence)
    for label,changed in malformed(source):
        for capacity in (0,REPLY):
            reject(probe,changed,output[:capacity],workspace,INVALID,label+f"-{capacity}","malformed",evidence)

def inventory(rows):
    return [{"label":label,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} for label,raw in rows]

def execute(spec,binaries,work,report):
    raw=raw_cases();typed=snapshots()
    input_frames=records([value for _,value in raw]);input_snapshots=records([value for _,value in typed])
    inventories={"raw":inventory(raw),"snapshots":inventory(typed)}
    expected=spec["contract"]["corpus"]
    assert (len(raw),len(typed),len(input_frames),len(input_snapshots))==(
        expected["raw_cases"],expected["snapshot_cases"],expected["raw_input_bytes"],expected["snapshot_input_bytes"])
    assert hashlib.sha256(input_frames).hexdigest()==expected["raw_input_sha256"]
    assert hashlib.sha256(input_snapshots).hexdigest()==expected["snapshot_input_sha256"]
    assert hashlib.sha256(json.dumps(inventories,sort_keys=True,separators=(",",":")).encode()).hexdigest()==expected["inventory_sha256"]
    for name,value in (("frame-input.bin",input_frames),("snapshot-input.bin",input_snapshots)):
        path=work/name;path.write_bytes(value);track(report,path)
    path=work/"cases.json";path.write_text(json.dumps(inventories,indent=2,sort_keys=True)+"\n");track(report,path)
    frame_answers={};snapshot_answers={}
    for name,row in binaries.items():
        for mode,filename,result in (("frames","frame-input.bin",frame_answers),("snapshots","snapshot-input.bin",snapshot_answers)):
            output=command([row["binary"]["path"],mode],work,"original-"+mode+"-"+name,
                           report,spec["env"],60,stdin=work/filename)
            result[name]=output.read_bytes()
    assert frame_answers["checked"]==frame_answers["optimized"],"original frame profiles differ"
    assert snapshot_answers["checked"]==snapshot_answers["optimized"],"original full-snapshot profiles differ"
    answers=split_records(frame_answers["checked"]);assert len(answers)==len(raw)
    statuses={word(answer,8) for answer in answers}
    assert statuses==set(range(19)),statuses
    report["original_domain_statuses"]=sorted(statuses)
    report.update(raw_frame_cases=len(raw),typed_cases=len(typed),original_profiles_equal=True,
        complete_original_snapshot_result_sha256=hashlib.sha256(snapshot_answers["checked"]).hexdigest(),
        complete_original_snapshot_result_bytes=len(snapshot_answers["checked"]),corpus=expected)
    evidence=Evidence(work)
    try:
        for library in spec["libraries"]:
            probe=Probe(library,evidence)
            for (label,source),answer in zip(raw,answers):compare(probe,source,answer,evidence,label)
            refusals(probe,evidence)
            index=next(i for i,(label,_) in enumerate(raw) if label=="maximum-owners-full-ID-internal")
            for extra in (0,31,MAXIMUM-REPLY):
                compare(probe,raw[index][1],answers[index],evidence,f"maximum-tail-{extra}","full-capacity",extra)
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda n:compare(probe,raw[index][1],answers[index],evidence,
                                               f"concurrent-max-{n}","concurrent"),range(8)))
    finally:
        report["native_calls"]=dict(evidence.counts);report["native_call_total"]=sum(evidence.counts.values())
        report["verified_native_calls"]=evidence.verified;evidence.close()
    assert report["verified_native_calls"]==report["native_call_total"]
    report["abi_buffer_bytes"]=dict(source=SOURCE,output=REPLY,workspace=WORK)
    report["raw_scalar_scope"]="Exact original prefix with count-only collections covers usize64; full original and actual typed objects are separately compared."
    return snapshot_answers["checked"]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--library-dir",type=Path,required=True)
    parser.add_argument("--build-profile",choices=("current-locked",),required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    run(parser.parse_args(),execute)

if __name__=="__main__":main()
