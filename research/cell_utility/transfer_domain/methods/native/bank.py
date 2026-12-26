"""Numerical oracle for the fixed division and cell profiles."""
import copy
import json
import subprocess
import time

import numpy as np
from prefix import Q,encoded,root
from ...recursive.fit import quant,require
from ..score import choose

SIZES = {"gate":(2,), "combined":(16,14), "staged":(16,16,16,5,16,14)}


def compile_heads(model):
    # The binary model stores the bias in column 64 of the input.
    gate = model.gate[np.r_[np.arange(64),np.arange(65,321),64]]
    history = np.vstack([model.text.T,np.zeros(len(model.available))])
    w = model.weight/Q
    merged = w@model.similarity+.5*history
    require(len(model.available)==30 and len(model.original)==53,"catalogue size")
    return dict(gate=gate,combined=quant(merged),
                staged=np.column_stack([model.weight,quant(history)]))


def oracle(x,w):
    require(x.dtype==w.dtype==np.int64 and x.ndim==w.ndim==2 and
            x.shape[1]+1==len(w) and len(w)<=1025 and
            np.all((x>=-Q)&(x<=Q)) and np.all((w>=-8*Q)&(w<=8*Q)),"oracle bounds")
    # Do not multiply a possible 1024 * Q * 8Q in i64 without a bound.
    require(int(np.abs(x).sum(axis=1).max())+Q<=64*Q,"row sum")
    a = x@w[:-1]+Q*w[-1]
    return np.where(a<0,-1,1)*(np.abs(a)//Q)


def packet(kind,identity,x,w):
    total = 0
    blocks = []
    for n in SIZES[kind]:
        blocks.append(dict(offset=total,rows=w[:,total:total+n].T.tolist()))
        total += n
    require(total==w.shape[1],"unassigned columns")
    return dict(profile="service-"+kind+"-v1",encoder=identity,
                blocks=blocks,features=x.tolist())


def run(binary,kind,identity,x,w):
    expected = oracle(x,w)
    total = 0
    nanos,calls,up,down,host = 0,0,0,0,0
    frozen = None
    outputs = []
    for start in range(0,len(x),1024):
        b = x[start:start+1024]
        tick = time.perf_counter_ns()
        frame = encoded(packet(kind,identity,b,w))
        process = subprocess.run([binary],input=frame,capture_output=True,timeout=90)
        require(not process.returncode and not process.stderr,process.stderr.decode()[:256])
        result = json.loads(process.stdout)
        z = np.array(result["logits"],dtype=np.int64)
        host += time.perf_counter_ns()-tick
        require(result["encodes"]==len(b) and np.array_equal(z,expected[start:start+len(b)]),
                "numeric discrepancy")
        if frozen is None:
            frozen = result["heads"]
        require(result["heads"]==frozen and len(set(frozen))==len(SIZES[kind]),"head mismatch")
        nanos += result["elapsed_ns"]
        up += len(frame)
        down += len(process.stdout)
        calls += 1
        total += len(b)
        outputs.append(z)
    return np.vstack(outputs),dict(encoder_calls=total,packets=calls,scalar_scores=int(expected.size),
        heads=frozen,widths=list(SIZES[kind]),parameters=w.size,input_bytes=up,
        timing=dict(native_ns=nanos,host_ns=host,reply_bytes=down))


def refusals(binary,w):
    original = packet("combined",root("synthetic"),np.zeros((1,1024),dtype=np.int64),w)
    def check(frame):
        p = subprocess.run([binary],input=encoded(frame),capture_output=True,timeout=15)
        require(p.returncode!=0 and not p.stdout,"invalid accepted or partial scores")
    first = copy.deepcopy(original)
    first["blocks"][0]["rows"][0][0] = 8*Q+1
    check(first)
    check(dict(original,blocks=original["blocks"][::-1]))
    check(dict(original,features=[[]]))
    check(dict(original,profile="unregistered"))
    check(dict(original,unknown=True))
    check(dict(original,blocks=original["blocks"][:1]))
    check(dict(original,features=[[0]*1024,[9*Q]*1024]))
    return 7


def safe(x,w,combined):
    # Bound the error against exact folded real coefficients, plus a separate FP allowance.
    column = float(np.abs(w[:-1]).sum(axis=0).max())/Q
    row = np.abs(x).sum(axis=1)
    require(len(w)<=1025 and row.max()<=64 and column<=8192,"margin profile")
    return 1+.5*column+(.5*(1+row)+2 if combined else 1)


def audit(reference,integer,error):
    difference = np.abs(integer-Q*reference).max(axis=1)
    require(np.all(difference<=error),"roundoff bound")
    gap = np.partition(integer,-2,axis=1)[:,-2:]
    confident = gap[:,1]-gap[:,0]>2*error
    changed = choose(reference)!=choose(integer)
    require(not (changed&confident).any(),"unsafe decision")
    return confident,dict(maximum_ticks=float(difference.max()),bound_ticks=float(np.max(error)),
        changes=int(changed.sum()),ties=int((choose(integer)==-2).sum()),
        protected=int(confident.sum()))
