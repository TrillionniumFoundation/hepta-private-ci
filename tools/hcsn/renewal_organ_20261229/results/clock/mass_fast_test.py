"""Synthetic endpoint and timing checks of the sign-only certificate."""
from pathlib import Path
import sys,hashlib,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mass_test import Engine,MassLive,CASES,load_reference,verify,fail,reference,sign,words
from mass_fast import Reader

def endpoint(c,x,policies):
    e=c.h
    outcomes=[]
    for bits in (8,43):
        r=Reader(c,bits)
        n=0
        for index in [None]+list(range(12)):
            z=sum(x.p)-sum(x.m)if index is None else x.p[index]-x.m[index]
            verify(r.direction(index)==sign(z))
            n+=1
        for parent,l,h,d in policies:
            v=reference(x,parent,l,h,d)[0]
            verify(v==r.compare(parent,l,h,d))
            verify(r.aggregate(parent)==-parent*sign(sum(x.p)-sum(x.m)))
            verify(r.component0(parent)==-parent*sign(x.p[0]-x.m[0]))
            k=r.veto_floor(parent,h,d,48)
            x0,y0=(x.m,x.p)if parent==1 else (x.p,x.m)
            a=d*(sum(x0)-sum(y0))+h*(x0[0]-y0[0])
            expected=max(0,-((-a)//sum(y0)))
            verify(k==(expected if expected<=48 else None))
        outcomes.append((r.attempts,r.fallback))
    return outcomes

def run(deps,clock,out):
    Live=load_reference(clock)
    e=Engine(deps)
    groups=[[0,0],[0,0]]
    def add(c,x,extra=None):
        policies=[(p,l,h,64)for p in (-1,1)for l,h in
                  ((0,0),(1,0),(48,16384),(34,17),(4,6336))]
        if extra:policies.append(extra)
        for a,b in zip(groups,endpoint(c,x,policies)):
            a[0]+=b[0]
            a[1]+=b[1]
    for seq in words():
        x=Live()
        for s in seq:
            x.feed(s)
            if x.t in (32,96):
                c=MassLive.restore_trusted(x.pack(),e)
                add(c,x)
                if x.t==32:
                    r=Reader(c)
                    c.feed(-1)
                    verify(fail(lambda:r.compare(1)))
    for n,v,l,h,p in CASES:
        x=Live()
        for i in range(n):x.feed(2*((v>>i)&1)-1)
        add(MassLive.restore_trusted(x.pack(),e),x,(p,l,h,64))
    verify(groups[0][1]>groups[1][1]>0)
    timings=[]
    for n in (32,96):
        x=Live()
        for s in list(words())[-1][:n]:x.feed(s)
        for kind in ('full','interval'):
            c=MassLive.restore_trusted(x.pack(),e)
            steps=e.steps;calls=e.calls
            check=0
            clock0=time.process_time_ns()
            r=Reader(c)if kind=='interval'else c
            for i in range(128):
                v=r.compare(1,i%49,128*i,64)
                verify(v==reference(x,1,i%49,128*i,64)[0])
                check+=v
            elapsed=time.process_time_ns()-clock0
            timings.append(dict(n=n,kind=kind,total=128,cpu_ns=elapsed,
                         calls=e.calls-calls,steps=e.steps-steps,sum_signs=check))
    out=Path(out);out.mkdir(exist_ok=True)
    for name,d in [('mass_fast_report',dict(queries_and_fallback=dict(zip(('8','43'),groups)),cells=28)),
                   ('mass_fast_times',timings)]:
        raw=(json.dumps(d,indent=2,sort_keys=True)+'\n').encode()
        (out/(name+'.json')).write_bytes(raw)
        print(name,d,hashlib.sha256(raw).hexdigest())

if __name__=='__main__':
    run(*sys.argv[1:])
