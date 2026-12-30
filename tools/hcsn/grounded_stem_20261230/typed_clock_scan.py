"""Masked attention for six fixed queries. Online normalized statistics replace the full KV log."""
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import sys,json
import numpy as np
if __package__:
    from . import typed_clock_eval as ev,typed_clock_parser as parser
else:
    import typed_clock_eval as ev,typed_clock_parser as parser

m,c=ev.m,ev.c
RATE=np.float32(np.exp(-8.))


def projections(w):
    # A static hard eligibility mask from the same literal-token key matrix.
    return (w["k"].reshape(2,16,-1)[:,:6,:60]==0).copy()


def choose(x,w,heads):
    mid=x+heads.reshape(len(x),32)@w["out"].T
    z=mid+np.maximum(mid@w["up"].T,0)@w["down"].T
    score=z@w["read"].T
    value=1+((score[:,2:]>0)*m.BITS).sum(axis=1)
    valid=(abs(score[:,2:])>.5).all(axis=1)
    return np.where((score[:,:2]>.5)&valid[:,None],value[:,None],0)


def scan(events,w,mask,audit=False):
    b,n,_=events.shape
    xshape=(b,2,6,1)
    numerator=np.zeros((b,2,6,16),np.float32)
    denominator=np.ones(xshape,np.float32)
    gap=np.full(xshape,RATE,np.float32)
    bytes_per=(numerator.nbytes+denominator.nbytes+gap.nbytes)//b
    output=np.zeros((b,n,2),np.int32)
    if audit:
        # A separate F64 masked KV check. BOS is a zero value and always eligible.
        raw=np.zeros((b,2,n+1,16))
        active=np.ones((b,2,6,n+1),bool)
        worst=0.
    for i in range(n):
        e=events[:,i]
        x=m.encode(e,0,np.float32)
        q=(x@w["q"].T).reshape(b,2,1,16)[:,:,:,:6]*.25
        heads=q@(numerator/denominator)
        output[:,i]=choose(x,w,heads)
        key=mask[:,:,6*e[:,0]+e[:,1]].transpose(2,0,1)
        value=(x@w["v"].T).reshape(b,2,1,16)
        if audit:
            y=np.where(active[:,:,:,:i+1],8.*np.arange(i+1),-np.inf)
            prob=np.exp(y-y.max(axis=-1,keepdims=True))
            prob/=prob.sum(axis=-1,keepdims=True)
            expected=q.astype(float)@(prob@raw[:,:,:i+1])
            worst=max(worst,float(np.max(abs(expected-heads))))
            active[:,:,:,i+1]=key
            raw[:,:,i+1]=value[:,:,0]
        keep=key[:,:,:,None]
        numerator=np.where(keep,value+gap*numerator,numerator)
        denominator=np.where(keep,1+gap*denominator,denominator)
        gap=np.where(keep,RATE,gap*RATE)
    return output,bytes_per,worst if audit else None


def run():
    groups,_=ev.cases.groups()
    w=m.attention_weights()
    mask=projections(w)
    result={}
    for g,seq in groups.items():
        events=np.asarray(seq,np.int32)
        truth=np.asarray([list(c.oracle(x)) for x in seq],np.int64)
        wall,cpu=perf_counter_ns(),process_time_ns()
        out,size,_=scan(events,w,mask)
        timing=dict(wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu)
        report=ev.report(out,truth,None,size)
        c.need(report["wrong_steps"]==0 and size==864,"masked scan")
        result[g]=dict(**timing,**report)
    # Direct masked reference at all history lengths up to 192, including simultaneous source changes.
    checks={}
    for g in ("quotient","mixed","hazards"):
        events=np.asarray(groups[g],np.int32)
        out,size,worst=scan(events,w,mask,True)
        c.need(ev.digest(out)==result[g]["output_sha"] and worst<2e-6,"KV equivalence")
        checks[g]=worst
    return dict(schema="typed_clock.scan.v1",parser=parser.run(),groups=result,
        f64_attention_delta=checks,mask_bytes=mask.nbytes,decay=float(RATE),weights=ev.parameter_report(w),
        source={k:ev.hashfile(ev.ROOT/k) for k in ("typed_clock_scan.py","typed_clock_parser.py")})


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
