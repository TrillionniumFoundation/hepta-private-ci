"""Continue the same cell states through a short reset and durable winner write."""
from pathlib import Path
import subprocess
import tempfile
import json
import sys

import numpy as np
from charge.replay import batch,design,packed,ROOT,TASKS
from implicit.cell import step,channels,prescribe,R0
from overwrite.replay import norm

B=.0135/2
RHO=(1.-B)/(1.+B)


def launch(scores):
    # No sorting, label, or discrete prediction inside the local race.
    d=scores[:,:,None]-scores[:,None,:]
    t=np.clip(.5+.5*d/1.e-5,0.,1.)
    w=t*t*(3.-2.*t)
    j=np.arange(scores.shape[1])
    w[:,j,j]=1.
    return -.5*w.prod(2)


def aim(s,h,n,span):
    risk=lambda m:channels(m)[1]-R0
    def residual(x):
        return (RHO**n*(h-R0)+(1.-RHO)*RHO**(n-1)*risk((s+x)/2.)
                +(RHO-RHO**(n-1))*risk(x)+(1.-RHO)*risk(x/2.))
    lo,hi=np.full_like(s,-span),np.full_like(s,span)
    assert np.all(residual(lo)>0) and np.all(residual(hi)<0)
    for _ in range(38):
        mid=(lo+hi)*.5
        pos=residual(mid)>0
        lo=np.where(pos,mid,lo)
        hi=np.where(pos,hi,mid)
    return .5*(lo+hi)


def compute(data,exe,name,n):
    z,w,truth,scale,_=design(data,name)
    target=(z@w).argmax(1)
    buf=[]
    for i in range(0,len(z),128):
        part=z[i:i+128,None,:]*w.T[None,:,:]
        buf.append(batch(exe,part,scale,8.e-13))
    out=np.concatenate(buf).reshape(len(z),w.shape[1],22)
    log,nbytes=packed(out[:,:,6],19)
    score=log/(.45*scale)
    drive=launch(score)
    winner=np.eye(w.shape[1],dtype=bool)[target]
    assert np.all(drive[winner]==-.5) and np.all(drive[~winner]==0.)
    # Preserve both plant coordinates exactly. Control sees only observer outputs.
    s,h,x,y=[out[:,:,j] for j in range(18,22)]
    start=float(np.max(abs(s))),float(np.max(abs(h-R0)))
    assert start[0]<.003 and start[1]<.002
    fixed=aim(x,y,n,.21 if n==2 else .115)
    peak=max(abs(x-s).max(),abs(y-h).max())
    level=0.
    for j in range(n):
        goal=fixed if j<n-1 else np.zeros_like(s)
        u,_=prescribe(x,y,goal,.45,1.)
        level=max(level,float(abs(u).max()))
        s,h=step(s,h,u,.45,1.)
        prev,x=x,np.log1p(np.expm1(s))
        c,r,_,_=channels(.5*(x+prev))
        y=r+(1.-B)*((x-prev)/.45+c-u)
        peak=max(peak,abs(x-s).max(),abs(y-h).max())
    reset=float(norm(s,h).max())
    assert reset<.0003 and peak<1.e-10 and level<.53
    s,h=step(s,h,drive,.45,1.)
    up=np.zeros_like(s,dtype=np.int32)
    down=up.copy()
    rng=np.random.default_rng(203761)
    for j in range(2,558):
        # Independent, fixed-seed endpoint perturbations. No further label input.
        p,q=step(s,h,rng.choice([-4.9e-7,4.9e-7],size=s.shape),.45,1.)
        if j>103:
            up+=(p>=-.05)&(s<-.05)
            down+=(p<-.05)&(s>=-.05)
        if j==103:
            first=np.expm1(p)
        if j==139:
            second=np.expm1(p)
        s,h=p,q
    max_quote=np.maximum(abs(first),abs(second))
    worst_active=float(max_quote[winner].min()-.007)
    worst_quiet=float(max_quote[~winner].max()+.007)
    assert worst_active>.0145>worst_quiet
    assert np.all(up[winner]>=3) and np.all(down[winner]>=3)
    assert np.all(up[~winner]==0) and np.all(down[~winner]==0)
    observed=max_quote.argmax(1)
    assert np.array_equal(observed,target)
    return dict(task=name,rows=len(z),lanes=drive.size,bytes19=nbytes,
                tail_s=start[0],tail_h=start[1],max_observer_error=float(peak),
                max_reset_drive=level,reset_norm=reset,reset_ticks=n,
                active_lower=worst_active,quiet_upper=worst_quiet,
                min_up=int(up[winner].min()),min_down=int(down[winner].min()),
                quiet_crossings=int((up[~winner]+down[~winner]).sum()),
                changed=int(np.sum(observed!=target)),correct=int(np.sum(observed==truth)))


def check(rows):
    assert [(r["task"],r["reset_ticks"]) for r in rows]==[(task,t) for t in (2,3) for task in TASKS]
    assert [r["correct"] for r in rows]==[328,2713,327]*2
    assert sum(r["lanes"] for r in rows)==46884
    for r in rows:
        assert r["reset_norm"]<.0003 and r["reset_ticks"] in (2,3)
        assert r["active_lower"]>.0145>r["quiet_upper"]
        assert r["min_up"]>=3 and r["min_down"]>=3
        assert r["changed"]==0 and r["quiet_crossings"]==0


if __name__=="__main__":
    assert __debug__
    path=ROOT/"pulse.json"
    if len(sys.argv)>1:
        rows=[]
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"slot"
            subprocess.run(["g++","-std=c++17","-O3","-fopenmp","-ffp-contract=off",
                            ROOT/"slot.cpp","-o",exe],check=True)
            for n in (2,3):
                for task in TASKS:
                    rows.append(compute(sys.argv[1],exe,task,n))
                    print(rows[-1],flush=True)
        check(rows)
        if "--write" in sys.argv:
            path.write_text(json.dumps(rows,indent=2)+"\n")
    archive=json.loads(path.read_text())
    check(archive)
    if len(sys.argv)>1:
        for a,b in zip(rows,archive,strict=True):
            for k,v in a.items():
                if isinstance(v,float):
                    assert abs(v-b[k])<1.e-8
                else:
                    assert v==b[k]
