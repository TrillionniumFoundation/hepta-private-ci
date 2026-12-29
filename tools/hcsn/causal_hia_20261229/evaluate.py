"""One HIA call from Q24 hidden vectors to two final decisions per issue."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import argparse
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import tempfile
from time import perf_counter_ns
import numpy as np

from inputs import (EVENTS, HERE, LABELS, PINS, SEQS, SIZES, SOURCE, forward,
                    require, sha)

Q = 1<<24
S = 1<<30
MASK = 1<<63


def q24(matrix):
    require(np.isfinite(matrix).all() and np.max(np.abs(matrix))<=8,"Q24 input")
    return np.rint(matrix.astype("d")*Q).astype("<i8",order="C")


def bound(w):
    require(w.dtype=="<i8" and w.ndim==2 and w.shape[0]==16 and 1<=w.shape[1]<=2561
            and w.min()>=-8*Q and w.max()<=8*Q,"weights")
    # At most 2561 terms of magnitude 8Q. Compute the final product in Python.
    limit=int(np.abs(w).sum(axis=1).max())*(8*Q)
    require(limit<MASK,"unsafe dot bound")
    return limit


def trunc(n,d):
    return (-1 if n<0 else 1)*(abs(n)//d)


def product(a,b):
    return (a*b+S//2)//S


def exponential(z):
    require(0<=z<=8*S,"exp domain")
    y=(z+8)//16
    a=S
    for k in range(10,0,-1):
        a=S-(y*a+k*S//2)//(k*S)
    for _ in range(4):
        a=product(a,a)
    require(0<=a<=S,"exp range")
    return a


def update(prior,drive,clock):
    x=round(.825*S)-64*drive
    e=exponential(2*abs(x))
    hit=product(5*S//8+x//2,e) if x>=0 else S-product(3*S//8,e)
    rate = S//2+hit
    eq = (S*S//2)//rate
    inv = S*S//(S+exponential(64*abs(clock)))
    dt = round(.05*S)+product(round(.95*S),inv if clock>=0 else S-inv)
    decay = exponential(product(rate,dt))
    da = decay//64
    ra = (S-decay)*eq//(64*S)
    require(0<=da<=122*Q//125 and ra>=0 and da+ra<=Q,"state invariant")
    new = (da*prior+Q//2)//Q+ra
    require(0<=new<=Q,"state range")
    return new


def reference(weights, keys, silent):
    # Independent integer arithmetic. Python integers have unbounded precision.
    trace=[]
    scores=[]
    projection=[]
    for key in keys:
        projection.append([trunc(sum(a*b for a,b in zip(key,row,strict=True)),Q)
                           for row in weights])
    for c in range(4):
        a=b=22*Q//64
        r=t=S
        best=None
        for row in projection:
            u,v,x,y=row[c::4]
            a,b=update(a,u,x),update(b,v,y)
            r,t=(92*r+50)//100,(65*t+50)//100
            ss=trunc((64*a-22*Q)*S,6*(S-r))
            ff=trunc((64*b-22*Q)*S,6*(S-t))
            best=ff if best is None else max(best,ff)
            trace.extend([u,v,x,y,a,b,ss,ff,best])
        strength=trunc((65*ss+35*best)*[100,100,145,140][c],10000)
        scores.append(strength+round([.010,.005,.002,0][c]*Q))
    raw=scores.index(max(scores))
    return tuple(scores+[raw,4 if silent else raw]+trace)


class Runner:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path=Path(tmp)/"clock.so"
        src=(HERE/"network.hepta").read_bytes()
        info=build_core(assemble_program(src),path,kind="shared",backend="native",
                        foreign_buffer_exports=(("classify",1<<20),))
        require(info["ok"] and sha(path.read_bytes())==info["artifact_sha256"],"native")
        self.info={k:info[k] for k in ("artifact_sha256","implementation_sha256","core_sha256",
                                       "target","artifact_bytes","machine_text_bytes")}
        self.info["source_sha256"]=sha(src)
        self.lib=ct.CDLL(str(path.resolve()))
        self.fn=self.lib.classify
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*3
        self.fn.restype=ct.c_uint64
        self.calls=self.ns=0

    def invoke(self,weights,packet,nbytes,*,bad=False):
        require(len(weights)<=1<<20 and len(packet)<=1<<20 and 0<nbytes<=1<<20,"frame")
        dst=ct.create_string_buffer(nbytes)
        w=ct.create_string_buffer(weights,len(weights))
        x=ct.create_string_buffer(packet,len(packet))
        start=perf_counter_ns()
        status=self.fn(w,len(weights),x,len(packet),dst,nbytes)
        self.ns += perf_counter_ns()-start
        self.calls+=1
        require(w.raw==weights and x.raw==packet,"input mutation")
        require(status==int(bad),"native status")
        if not bad:
            return struct.unpack(f"<{nbytes//8}q",dst.raw)

    def run(self,w,key,first_event):
        # Mandatory validation before calling the checked native build.
        bound(w)
        require(type(first_event) is int and 0<=first_event<=31 and key.ndim==2 and 1<=len(key)<=12 and
                key.shape[1]==w.shape[1] and key.dtype=="<i8" and
                key.min()>=-8*Q and key.max()<=8*Q and (key[:,-1]==Q).all(),"keys")
        packet=struct.pack("<Q",first_event)+key.tobytes()
        return self.invoke(w.tobytes(),packet,48+288*len(key))


def controls(kernel):
    w=np.zeros((16,2),dtype="<i8")
    k=np.array([[Q,Q]],dtype="<i8")
    raw=w.tobytes()
    packet=struct.pack("<Q",0)+k.tobytes()
    d=336
    tests=[("truncated weights",raw[:-1],packet,d),
           ("partial row",raw,packet[:-1],d),
           ("missing input",raw,bytes(8),d),
           ("unknown event number",raw,struct.pack("<Q",32)+packet[8:],d),
           ("non-singleton unknown",raw,struct.pack("<Q",31)+k.tobytes()*2,48+288*2),
           ("thirteenth tick",raw,bytes(8)+k.tobytes()*13,48+288*13),
           ("short output",raw,packet,d-1)]
    for name,row,first,second in (("drive outside",0,0,3*Q+1),("clock outside",8,8*Q,Q)):
        x=w.copy()
        x[row]=[first,second]
        bound(x)
        tests.append((name,x.tobytes(),packet,d))
    for _,weights,data,length in tests:
        kernel.invoke(weights,data,length,bad=True)
    before=kernel.calls
    unsafe=np.full((16,513),8*Q,dtype="<i8")
    unsafe[:,-1]=0
    large=np.full((1,513),8*Q,dtype="<i8")
    large[:,-1]=Q
    bad_k=k.copy()
    bad_k[0,0]=8*Q+1
    for name,tw,tk,reason in (("prefix bound",unsafe,large,"unsafe dot bound"),
                              ("invalid feature",w,bad_k,"keys"),
                              ("missing bias",w,k*0,"keys")):
        try:
            kernel.run(tw,tk,0)
        except ValueError as e:
            require(str(e)==reason,name)
        else:
            raise AssertionError(name)
    require(kernel.calls==before,"invalid frame dispatched")
    grid=( -3*Q,-1,0,round(.825*Q),3*Q )
    cases=0
    for drive in grid:
        for clock in (-8*Q,-1,0,1,8*Q):
            w[:8,-1]=drive
            w[8:,-1]=clock
            keys=np.repeat(k,12,axis=0)
            got=kernel.run(w,keys,0)
            require(got==reference(w.tolist(),keys.tolist(),False),"extreme trace")
            cases+=1
    # Probe actual scalar exports from the same native artifact.
    exp=kernel.lib.expminus
    exp.argtypes=(ct.c_int64,)
    exp.restype=ct.c_int64
    max_err=0.
    for i in range(8193):
        word=i*(S//1024)
        z=exp(word)
        require(z==exponential(word),"exponential grid")
        max_err=max(max_err,abs(z/S-math.exp(-word/S)))
    advance=kernel.lib.advance
    advance.argtypes=(ct.c_int64,)*3
    advance.restype=ct.c_int64
    max_state_err=0
    for j in range(-32,33):
        for i in range(-32,33):
            drive,clock=3*j*Q//32,8*i*Q//32
            x=.825-drive/Q
            hit=((.625+.5*x)*math.exp(-2*x) if x>=0 else 1-.375*math.exp(2*x))
            rate=.5+hit
            dt=.05+.95/(1+math.exp(-clock/Q))
            decay=math.exp(-dt*rate)
            da=int(Q*decay)
            ra=int(Q*(1-decay)*.5/rate)
            for previous in (0,22*Q//64,Q):
                state=advance(previous,drive,clock)
                require(state==update(previous,drive,clock),"state grid")
                ref=(previous*da+Q//2)//Q+ra
                max_state_err=max(max_state_err,abs(state-ref))
    return dict(exp_points=8193,max_abs_exp_error=max_err,state_points=65*65*3,
                max_state_q24_units=max_state_err,
                native_rejections=[t[0] for t in tests],host_rejections=3,
                overflow_bound_rejected=512*(8*Q)**2,extreme_12_tick_sequences=cases)


def evaluate(preset,keys,w,original,info,kernel):
    start_calls,start_ns=kernel.calls,kernel.ns
    expected=np.asarray(json.loads((SOURCE/"results/continuous.json").read_bytes())[preset])
    frozen=json.loads((SOURCE/"results/decisions.json").read_bytes())[preset]
    words=q24(w)
    weights=words.tolist()
    archive=sha256()
    n=total=0
    score=[]
    forced=[]
    optional=[]
    lo,hi=Q,0
    for i,ids in enumerate(SEQS):
        k=q24(keys[i,:len(ids)])
        silent=ids==[31]
        got=kernel.run(words,k,ids[0])
        ref=reference(weights,k.tolist(),silent)
        require(got==ref,f"integer trace {i}")
        states=got[10::9]+got[11::9]
        lo=min(lo,min(states))
        hi=max(hi,max(states))
        n+=len(ids)
        total+=len(got)
        score.append(got[:4])
        forced.append(got[4])
        optional.append(got[5])
        archive.update(struct.pack(f"<{len(got)}q",*got))
    require(forced==frozen and original.argmax(1).tolist()==forced,"decision changed")
    require(all((pick==4)==(ids==[31]) for pick,ids in zip(optional,SEQS)),"abstain")
    targets=[LABELS.index(r["label"]) for r in EVENTS]
    correct=lambda predictions: sum(a==b for a,b in zip(predictions,targets,strict=True))
    diff=abs(np.asarray(score)/Q-original)
    info.update(max_abs_vs_recomputed=float(diff.max()),mean_abs_vs_recomputed=float(diff.mean()),
                max_abs_vs_archive=float(abs(np.asarray(score)/Q-expected).max()),
                hidden_width=w.shape[1]-1,projection_word_products=n*words.size,
                q48_sum_absolute_bound=bound(words),matrix_q24_sha256=sha(words.tobytes()),
                ready_state_min=lo,ready_state_max=hi,real_ticks=n,
                checked_words=total,trace_sha256=archive.hexdigest(),
                hia_classify_calls=kernel.calls-start_calls,hia_classify_ffi_ns=kernel.ns-start_ns,
                forced_correct=correct(forced),forced_count=len(forced),differences_from_frozen=0,
                optional_abstentions=optional.count(4),accepted_correct=correct(optional),
                accepted_count=len(optional)-optional.count(4),scores_q24=score,
                prediction=forced,selective=optional)
    return info


def run(presets):
    out={}
    with tempfile.TemporaryDirectory() as temp:
        kernel=Runner(temp)
        checks=controls(kernel)
        for preset in presets:
            tmp=Path(temp)/preset
            tmp.mkdir()
            out[preset]=evaluate(preset,*forward(preset,tmp),kernel)
        return dict(authority="DENY_ALL",external_actions=0,source=PINS,controls=checks,
                    kernel=kernel.info,executions=kernel.calls,python_files={
                    n:sha((HERE/n).read_bytes()) for n in ("inputs.py","evaluate.py")},results=out)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--sizes",nargs="+",choices=tuple(SIZES),default=tuple(SIZES))
    print(json.dumps(run(ap.parse_args().sizes),sort_keys=True,indent=2,allow_nan=False))
