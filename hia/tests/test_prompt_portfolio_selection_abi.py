#!/usr/bin/env python3
"""Compare both actual native entry symbols with complete frozen Rust receipts.

Use the repository current-locked entry or the preserved exact-input --spec
component entry. Neither compiles HIA, creates a producer, changes deadlines,
or alters product source.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import threading
import time
import traceback

from prompt_portfolio_selection_compile_originals import compile_originals, identity, verify
from prompt_portfolio_selection_cases import cases, original_input
from prompt_portfolio_selection_protocol import (
    CAP,HEADER,WORK_HEADER,PAGE,INVALID,SHORT,word,put,layout,workspace,
    candidate_frame,edge_frames,check_reply,answer_from_output,
)

class Evidence:
    def __init__(self, directory):
        self.data=(directory/"native-buffers.bin").open("xb")
        self.rows=(directory/"native-calls.jsonl").open("x")
        self.index={}
        self.lock=threading.Lock()
        self.counts=Counter()
    def put(self, raw):
        digest=hashlib.sha256(raw).hexdigest()
        key=(len(raw),digest)
        if key not in self.index:
            self.index[key]=dict(offset=self.data.tell(),bytes=len(raw),sha256=digest)
            self.data.write(raw)
        return self.index[key]
    def record(self,row,buffers):
        with self.lock:
            row["buffers"]={name:self.put(raw) for name,raw in buffers.items()}
            self.rows.write(json.dumps(row,sort_keys=True)+"\n")
            self.rows.flush(); self.data.flush()
            self.counts[row["group"]]+=1
    def close(self):
        self.data.close();self.rows.close()

class Guard:
    def __init__(self, body):
        self.length=len(body)
        self.array=(ctypes.c_ubyte*(len(body)+82))()
        self.array[:]=bytes([0xA5])*33+body+bytes([0xA5])*49
        self.pointer=ctypes.cast(ctypes.byref(self.array,33),ctypes.c_void_p)
    def complete(self):
        return bytes(self.array)
    def body(self):
        return bytes(self.array)[33:33+self.length]
    def guards(self):
        raw=bytes(self.array)
        assert raw[:33]==bytes([0xA5])*33 and raw[33+self.length:]==bytes([0xA5])*49

class Probe:
    def __init__(self,row,evidence):
        verify({key:row[key] for key in ("path","bytes","sha256")})
        self.library=ctypes.CDLL(row["path"])
        self.function=getattr(self.library,row["symbol"])
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype=ctypes.c_uint64
        self.symbol=row["symbol"];self.evidence=evidence
    def invoke(self,source,output,work,label,group="case",write_output=None,write_work=None):
        assert max(map(len,(source,output,work)))<=CAP
        si,so,sw=Guard(source),Guard(output),Guard(work)
        started=time.monotonic()
        returned=self.function(si.pointer,len(source),so.pointer,len(output),sw.pointer,len(work))
        elapsed=time.monotonic()-started
        self.evidence.record(dict(symbol=self.symbol,label=label,group=group,
            returned=returned,elapsed_seconds=elapsed,source_bytes=len(source),
            output_capacity=len(output),workspace_capacity=len(work)),{
            "source_before":bytes([0xA5])*33+source+bytes([0xA5])*49,
            "source_after":si.complete(),
            "output_before":bytes([0xA5])*33+output+bytes([0xA5])*49,
            "output_after":so.complete(),
            "work_before":bytes([0xA5])*33+work+bytes([0xA5])*49,
            "work_after":sw.complete()})
        si.guards();so.guards();sw.guards()
        assert si.body()==source
        if write_output is not None: assert so.body()[write_output:]==output[write_output:]
        if write_work is not None: assert sw.body()[write_work:]==work[write_work:]
        return returned,so.body(),sw.body()

def read_results(raw):
    results=[];offset=0
    while offset<len(raw):
        assert offset+8<=len(raw)
        length=struct.unpack_from("<Q",raw,offset)[0];offset+=8
        assert offset+length<=len(raw)
        results.append(raw[offset:offset+length]);offset+=length
    return results

def check_case(probe,case,expected,chains):
    widths=layout(case);work=workspace(case,widths)
    output=bytes([0x6D])*widths["output"]
    factor_before=work[WORK_HEADER:widths["factor_stop"]]
    emitted=(0,0);sequence=1;calls=0;offsets=[]
    started=time.monotonic()
    def call(source,label,consumed,seq,terminal):
        nonlocal output,work,emitted,calls
        returned,output,work=probe.invoke(source,output,work,label,
            write_output=widths["output"],write_work=widths["work"])
        assert returned==widths["output"]
        assert work[WORK_HEADER:widths["factor_stop"]]==factor_before
        phase,emitted=check_reply(case,widths,output,work,consumed,seq,emitted,terminal)
        calls+=1
        return phase
    phase=call(candidate_frame(case,widths,0,0),case.label+"/init",0,1,False)
    if phase!=3:
        assert phase==1
        for offset,count,source in edge_frames(case,widths):
            sequence+=1;offsets.append(offset)
            assert call(source,case.label+f"/edge-{offset}",offset+count,sequence,False)==1
        phase=call(candidate_frame(case,widths,2,sequence),case.label+"/final",widths["e"],sequence,True)
        assert phase in (2,3)
    actual=answer_from_output(case,widths,output)
    assert actual==expected,(case.label,hashlib.sha256(actual).hexdigest(),hashlib.sha256(expected).hexdigest())
    assert calls<=2+(widths["e"]+PAGE-1)//PAGE
    row=dict(label=case.label,symbol=probe.symbol,passed=True,calls=calls,edge_offsets=offsets,
             whole_sequence_seconds=time.monotonic()-started,
             actual_result_sha256=hashlib.sha256(actual).hexdigest(),
             original_result_sha256=hashlib.sha256(expected).hexdigest())
    chains.write(json.dumps(row,sort_keys=True)+"\n");chains.flush()

def rejection_cases(probe,empty,small):
    # Sweep only the minimum structural frame. Large frames use explicit edges.
    widths=layout(empty);source=candidate_frame(empty,widths,0,0);work=workspace(empty,widths)
    for capacity in range(widths["output"]):
        before=bytes([0x6D])*capacity
        returned,out,after=probe.invoke(source,before,work,f"output-short-{capacity}","short")
        assert returned==SHORT and out==before and after==work
    for capacity in range(widths["work"]):
        before=bytes([0x6D])*widths["output"];short_work=work[:capacity]
        returned,out,after=probe.invoke(source,before,short_work,f"work-short-{capacity}","short")
        assert returned==SHORT and out==before and after==short_work
    malformed=[]
    for at,value in [(0,0),(0,2),(8,3),(16,4097),(24,1000001),(32,0),(32,129),
                     (40,262145),(48,262145),(56,1),(64,1),(72,1),(80,1),(88,1),(160,1),(248,1)]:
        raw=bytearray(source);put(raw,at,value);malformed.append((f"word-{at}-{value}",bytes(raw)))
    malformed.extend((f"length-{length}",source[:length]) for length in (0,1,7,8,255))
    malformed.append(("trailing",source+b"x"))
    for label,raw in malformed:
        for capacity in (0,widths["output"]):
            returned,_,_=probe.invoke(raw,bytes([0x6D])*capacity,work,label,"malformed")
            assert returned==INVALID
    # A valid INIT followed by corrupt, bounded continuation metadata or indices.
    widths=layout(small);source=candidate_frame(small,widths,0,0);initial=workspace(small,widths)
    returned,base_output,base_work=probe.invoke(source,bytes([0x6D])*widths["output"],initial,"prepare-negative-state","negative-setup")
    assert returned==widths["output"] and word(base_output,8)==1
    final=candidate_frame(small,widths,2,1)
    mutations=[]
    for at,value in [(0,0),(8,0),(16,widths["n"]+1),(56,1),(64,1),(80,2),(88,2),(176,1),(536,1)]:
        w=bytearray(base_work);put(w,at,value);mutations.append((f"workspace-{at}",base_output,bytes(w),final))
    for at,value in [(8,2),(16,1),(24,0),(56,1),(64,1),(80,2),(88,1),(160,1),(168,1),(176,1)]:
        out=bytearray(base_output);put(out,at,value);mutations.append((f"output-{at}",bytes(out),base_work,final))
    w=bytearray(base_work);struct.pack_into("<I",w,WORK_HEADER+144*widths["n"],widths["n"])
    mutations.append(("factor-index-out-of-range",base_output,bytes(w),final))
    w=bytearray(base_work);put(w,WORK_HEADER,129)
    mutations.append(("factor-length-out-of-range",base_output,bytes(w),final))
    raw=bytearray(final);put(raw,72,2)
    mutations.append(("final-sequence",base_output,base_work,bytes(raw)))
    for label,out,w,raw in mutations:
        returned,_,_=probe.invoke(raw,out,w,label,"continuation",
                                  write_output=widths["output"],write_work=widths["work"])
        assert returned==INVALID,(label,returned)
    # Oversized buffers are rejected by the actual Rust safe bridge before FFI;
    # do not bypass that product guard merely to exercise this raw harness.


def large_capacity_cases(probe,case):
    widths=layout(case);source=candidate_frame(case,widths,0,0);base_work=workspace(case,widths)
    for output_capacity,work_capacity in (
        (0,widths["work"]),(widths["output"]-1,widths["work"]),
        (widths["output"],0),(widths["output"],widths["work"]-1),
    ):
        before_output=bytes([0x6D])*output_capacity
        before_work=base_work[:work_capacity]
        returned,out,after=probe.invoke(source,before_output,before_work,
            f"large-short-{output_capacity}-{work_capacity}","large-capacity")
        assert returned==SHORT and out==before_output and after==before_work
    for extra in (0,17):
        before_output=bytes([0x6D])*(widths["output"]+extra)
        before_work=base_work+bytes([0x6D])*extra
        returned,out,after=probe.invoke(source,before_output,before_work,
            f"large-exact-or-tail-{extra}","large-capacity",
            write_output=widths["output"],write_work=widths["work"])
        assert returned==widths["output"]
        phase,_=check_reply(case,widths,out,after,0,1,(0,0),False)
        assert phase==1

def cross_page_rejections(probe,case):
    widths=layout(case);assert widths["e"]==3073 and widths["c"]==1
    work=workspace(case,widths);out=bytes([0x6D])*widths["output"]
    returned,out,work=probe.invoke(candidate_frame(case,widths,0,0),out,work,
                                  "cross-page-init","negative-setup")
    assert returned==widths["output"] and word(out,8)==1
    frames=list(edge_frames(case,widths))
    offset,count,first=frames[0];assert (offset,count)==(0,3072)
    returned,out,work=probe.invoke(first,out,work,"cross-page-prefix","negative-setup")
    assert returned==widths["output"] and word(out,56)==3072
    last=frames[1][2]
    mutations=[]
    for at,value in [(56,0),(64,2),(72,1)]:
        raw=bytearray(last);put(raw,at,value)
        mutations.append((f"source-{at}",bytes(raw),out,work))
    raw=bytearray(last);put(raw,256,0)
    mutations.append(("wrong-kind-after-boundary",bytes(raw),out,work))
    # Duplicate the exact previous full pair across the window boundary.
    raw=bytearray(last)
    put(raw,264,word(work,256));put(raw,272,word(work,392))
    raw[280:408]=work[264:392];raw[408:536]=work[400:528]
    mutations.append(("duplicate-cross-page-pair",bytes(raw),out,work))
    for at,value in [(256,129),(392,129),(528,0)]:
        changed=bytearray(work);put(changed,at,value)
        mutations.append((f"last-raw-state-{at}",last,out,bytes(changed)))
    mutations.append(("final-before-last-page",candidate_frame(case,widths,2,3),out,work))
    for label,source,original_output,original_work in mutations:
        returned,_,_=probe.invoke(source,original_output,original_work,
            label,"cross-page",write_output=widths["output"],write_work=widths["work"])
        assert returned==INVALID,(label,returned)



def irrelevant_order_rejections(probe,case):
    widths=layout(case);assert widths["e"]==5 and widths["c"]==5
    work=workspace(case,widths);out=bytes([0x6D])*widths["output"]
    returned,out,work=probe.invoke(candidate_frame(case,widths,0,0),out,work,
                                  "irrelevant-order-init","negative-setup")
    assert returned==widths["output"] and word(out,8)==1
    frames=list(edge_frames(case,widths));assert len(frames)==1
    original=frames[0][2]
    # The first two pairs contain absent factors. They still participate in raw
    # BTreeSet ordering, even though neither produces a compressed table entry.
    swapped=bytearray(original)
    swapped[256:536]=original[536:816];swapped[536:816]=original[256:536]
    duplicate=bytearray(original);duplicate[536:816]=original[256:536]
    for label,source in (("irrelevant-swapped",bytes(swapped)),("irrelevant-duplicate",bytes(duplicate))):
        returned,_,_=probe.invoke(source,out,work,label,"irrelevant-order",
                                  write_output=widths["output"],write_work=widths["work"])
        assert returned==INVALID,(label,returned)

def execute(spec,work,report):
    for row in spec["all_inputs"]:verify(row)
    generated=[]
    with (work/"original-input.bin").open("xb") as stream:
        for case in cases():
            raw=original_input(case)
            generated.append(dict(label=case.label,offset=stream.tell(),bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),selection_domain=case.selection_domain))
            stream.write(struct.pack("<Q",len(raw))+raw)
    (work/"cases.json").write_text(json.dumps(generated,indent=2)+"\n")
    binaries=compile_originals(spec,work/"original-build")
    answers={}
    report["original_commands"]=[]
    for name,row in binaries.items():
        with (work/"original-input.bin").open("rb") as incoming:
            result=subprocess.run([row["path"]],stdin=incoming,capture_output=True,timeout=60)
        (work/(name+".stdout")).write_bytes(result.stdout);(work/(name+".stderr")).write_bytes(result.stderr)
        report["original_commands"].append(dict(name=name,argv=[row["path"]],
            returncode=result.returncode,timeout_seconds=60,
            stdout_sha256=hashlib.sha256(result.stdout).hexdigest(),
            stderr_sha256=hashlib.sha256(result.stderr).hexdigest()))
        assert result.returncode==0,(name,result.returncode)
        answers[name]=result.stdout
    assert answers["checked"]==answers["optimized"]
    expected=read_results(answers["checked"]);assert len(expected)==len(generated)
    evidence=Evidence(work)
    try:
        with (work/"chains.jsonl").open("x") as chains:
            for library in spec["libraries"]:
                probe=Probe(library,evidence)
                small_cases=[]
                for index,case in enumerate(cases()):
                    if case.label in ("empty","gain-cost-id-sort"):small_cases.append(case)
                    if case.selection_domain:check_case(probe,case,expected[index],chains)
                    if case.label=="full-public-domain-4096-262144-cross-kind":
                        large_capacity_cases(probe,case)
                    if case.label=="edge-kind-crossing-3073":
                        cross_page_rejections(probe,case)
                    if case.label=="bounded-irrelevant-edges-between-relevant":
                        irrelevant_order_rejections(probe,case)
                empty=next(case for case in small_cases if case.label=="empty")
                small=next(case for case in small_cases if case.label=="gain-cost-id-sort")
                rejection_cases(probe,empty,small)
                # Independent buffers on one shared immutable native image.
                checked_index=next(i for i,row in enumerate(generated) if row["label"]==small.label)
                class Sink:
                    def write(self,text): return len(text)
                    def flush(self): pass
                with ThreadPoolExecutor(max_workers=4) as pool:
                    list(pool.map(lambda i: check_case(probe,small,expected[checked_index],Sink()),range(8)))
        report["native_calls"]=dict(evidence.counts)
    finally:
        evidence.close()
    for row in spec["all_inputs"]:verify(row)
    report.update(passed=True,typed_cases=len(generated),zero_skips_within_selection_domain=True,
                  deferred_request_prevalidation_cases=sum(not row["selection_domain"] for row in generated),
                  note="Request prevalidation cases require the actual Rust caller gate; never counted as HIA selection calls.")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--spec",type=Path)
    parser.add_argument("--library-dir",type=Path)
    parser.add_argument("--build-profile",choices=("current-locked",))
    parser.add_argument("--rustc",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    if args.spec is None:
        if any(value is None for value in
               (args.library_dir,args.build_profile,args.rustc,args.report)):
            parser.error("repository entry requires --library-dir, --build-profile current-locked, --rustc and --report")
        from prompt_portfolio_selection_repo import run_repository
        run_repository(args,execute)
        return
    if any(value is not None for value in
           (args.library_dir,args.build_profile,args.rustc,args.report)):
        parser.error("--spec cannot be mixed with repository entry arguments")
    spec=json.loads(args.spec.read_text())
    assert spec["execution_authorized"] is True
    work=Path(spec["output"]);work.mkdir(exist_ok=False)
    report=dict(schema="hepta.prompt-selection-abi.v1",passed=False,original_revision="feea324da4e46b22af16614e10872a248b11800a",
                machine_code_execution=True,writer_qualification=False,
                arbitrary_unbounded_private_set_domain=False,
                per_buffer_capacity=CAP,original_rust_execution_timeout_seconds=60)
    try:
        execute(spec,work,report)
    except BaseException as error:
        report["error_type"]=type(error).__name__
        report["error"]=str(error)
        report["traceback"]=traceback.format_exc()
        raise
    finally:
        (work/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    main()
