"""Require output and workspace equality to the same upstream menu on all successes."""
from hashlib import sha256
import os
from pathlib import Path
from struct import pack_into
from tempfile import TemporaryDirectory

from budget159.dominance.replay import models
from budget159.shared.train import parse,save
from budget159.reproduce import read,require
from ..ldl.check import observe,pins,LIMITS
from ..learn.solve import packet,fixture,system
from ..learn.core import frames,HERE as PAST,SIZES
from .generate import HERE,ENTRY,EXPORTS,emit,compile_program


def build(root,tmp):
    kernel,identity = compile_program(emit(root),tmp)
    require(identity==read(HERE,"lock.json"),"locked image")
    return kernel,identity


def case(raw,work,out,expected,status):
    end = [raw,*expected]
    specs = [dict(argument=i,kind="mutbuf" if i else "readbuf",byte_length=len(q),
                  sha256=sha256(q).hexdigest()) for i,q in enumerate(end)]
    args = [dict(bytes_hex=s.hex()) for s in (raw,work,out)]
    return dict(function=ENTRY,arguments=args,
                expected=dict(status="returned",values=[status],buffers=specs)),end


def prepare(rows):
    raw = packet(*system(rows))
    _,end = fixture(raw)
    old = read(PAST,"native.json")[str(len(rows))]
    for i,word in enumerate(("input","scratch","output")):
        require(sha256(end[i]).hexdigest()==old[word+"_sha256"],"previous receipt")
    return case(raw[44944:],b"\xa5"*13144,b"\x5a"*1272,end[1:],0)


def failures():
    work,out = b"\x55"*13144,b"\x7a"*1272
    empty = bytes(23752)
    for label,raw,w,o in (("short",empty[:-1],work,out),("long",empty+b"x",work,out),
                          ("work",empty,work[:-1],out),("output",empty,work,out[:-1])):
        yield label,case(raw,w,o,[w,o],3)
    for label,k,v,code in (("first",0,float("nan"),1),("last",2968,float("inf"),1),
                           ("third_rhs",2967,float("-inf"),1),("asym",1,1.,6),
                           ("lambda",2968,-1.,5),("pivot",0,-1.,7),("zero",0,0.,7)):
        raw = bytearray(empty)
        pack_into("<d",raw,k*8,v)
        yield label,case(bytes(raw),work,out,[work,out],code)


def execute(kernel,identity,job,core=False):
    from hepta.hia_agent_runner import run_native_batch,run_reference_batch
    from hepta.hia_core_step_budget import RESEARCH_PROFILE,RESEARCH_MAX_STEPS,FIELD,POLICY_SCHEMA
    p,raw,sigs = kernel
    entry,end = job
    options = dict(LIMITS,foreign_buffer_exports=EXPORTS)
    if core:
        policy = {"schema":POLICY_SCHEMA,"profile":RESEARCH_PROFILE,FIELD:RESEARCH_MAX_STEPS}
        result = run_reference_batch(p,[entry],core_step_policy=policy,**options)
        ledger = observe(result,identity["core"],entry["expected"])["ledger"]
        require(ledger["core_step_policy"]==policy and 0<ledger["steps"]<=100000000,"steps")
        return dict(steps=ledger["steps"]),dict(wall_ns=int(result["wall_ns"]))
    result = run_native_batch(raw,sigs,[entry],capture_buffers=True,**options)
    observe(result,identity["image"],entry["expected"])
    require([row["data"] for row in result["captured_buffers"]]==end,"native bytes")
    return entry["expected"],dict(wall_ns=int(result["wall_ns"]),
                                  native_ns=int(result["report"]["total_native_ns"]))


def run(a,root):
    from hepta.hia_agent_store import AgentRejected
    pins(root)
    with models(a) as (assets,_),TemporaryDirectory(dir=a.out) as tmp:
        rows,_ = frames(a,assets)
        kernel,identity = build(root,Path(tmp))
        cases = {str(n):prepare(rows[:n]) for n in SIZES}
        cases.update(failures())
        receipts,clocks = {},{}
        for k,job in cases.items():
            if k=="long":
                try:
                    execute(kernel,identity,job)
                except AgentRejected as e:
                    require(e.code=="E_HIA_BUFFER_EXTENT","wrong shape rejection")
                    receipts[k] = dict(wrapper=e.code,executed=False)
                    continue
                raise ValueError("expected preflight refusal")
            receipts[k],clocks[k] = execute(kernel,identity,job)
            print(k,receipts[k]["values"],flush=True)
        save(a.out,"native.json",receipts)
        steps,clocks["reference"] = execute(kernel,identity,cases["8"],True)
        print("steps",steps,flush=True)
        save(a.out,"verified.json",dict(core=steps,identity=identity,keys=list(cases)))
        save(a.out,"initial_time.json",clocks)
    pins(root)


if __name__=="__main__":
    run(parse(),Path(os.environ["HN"]))
