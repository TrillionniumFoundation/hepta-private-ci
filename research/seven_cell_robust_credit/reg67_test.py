"""Check the HIA pool, finite-horizon integer invariants and worst-case feedback."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

from reg67_pool import U,W,CAP,T,BAD,Pool,load
from lineage_source import check,digest,wire


def domain(fns):
    _,mean,step=fns
    good=bad=0
    for w in (0,1,2,W,CAP-1,CAP,CAP+1,BAD):
        for z in (0,1,2,3,w//2,w,(w*U-1)%(1<<64),(w*U)%(1<<64),(w*U+1)%(1<<64),BAD):
            a=mean(w,z)
            if w==0 or w>CAP or z>w*U:
                check(a==BAD)
                bad+=1
            else:
                check(a==(2*z+w)//(2*w))
                good+=1
    grid=0,1,U//2-1,U//2,U//2+1,U-1,U,U+1,BAD
    for w,q,p,y in product((0,1,2,W-1,W,CAP,CAP+1,BAD),grid,grid,(0,1,2,BAD)):
        got=step(w,q,p,y)
        if w==0 or w>CAP or max(q,p)>U or y>1:
            check(got==BAD)
            bad+=1
        else:
            x=2*U**2+(q-y*U)*(q-p)
            check(got==(w*x+2*U**2-1)//(2*U**2))
            good+=1
    return dict(valid=good,invalid=bad)


def contract(fns):
    def fail(action):
        try:
            action()
        except ValueError:
            return 1
        raise ValueError("bad transition accepted")
    seen=0
    for names in (["only"],["dup","dup"],["a","b","c"],["", "b"],[1,2]):
        seen+=fail(lambda:Pool(fns,names))
    x=Pool(fns,("first","second"))
    seen+=fail(lambda:x.observe(0))
    for record in ({"first":1},{"second":0,"first":1},{"first":3,"final":2},
                   *({"first":0,"second":v} for v in (True,-1,0.25,None,U+1))):
        seen+=fail(lambda:x.propose(record))
    check(x.pending is None and x.round==0)
    check(x.propose({"first":0,"second":U})==U//2)
    seen+=fail(lambda:x.propose({"first":0,"second":U}))
    for label in (None,-1,True,0.5,2):
        seen+=fail(lambda:x.observe(label))
    x.observe(0)
    seen+=fail(lambda:x.observe(0))
    check(x.round==1 and x.weights[0]>x.weights[1])
    return seen


def table(fns):
    # Compare chronological updates on all 4096 twelve-bit paths. The model sees no future bit.
    stats=[]
    maximum=-10**30
    best=None
    for sequence in product((0,1),repeat=12):
        mix=Pool(fns,("zero","one","last","invert"))
        last=U//2
        for y in sequence:
            q=mix.propose(dict(zero=0,one=U,last=last,invert=U-last))
            mix.observe(y)
            last=y*U
        regret=mix.loss[0]-min(mix.loss[1:])
        check(regret<6*U**2)
        if maximum<regret:
            best=sequence
            maximum=regret
        stats.append([mix.weights,mix.loss])
    return dict(count=len(stats),sha256=digest(stats),maximum=maximum,witness=best)


def horizon(fns):
    out={}
    names=tuple(str(i) for i in range(16))
    for mode in ("zero","flip","quarters","adaptive"):
        model=Pool(fns,names)
        trace=sha256()
        peak=0
        gain=-10**30
        last=U//2
        for t in range(T):
            prob=[(U*k+6)//13 for k in range(14)]+[last,U-last]
            q=model.propose(dict(zip(names,prob,strict=True)))
            y={"zero":0,"flip":t%2,"quarters":(4*t//T)%2,"adaptive":int(q<U//2)}[mode]
            model.observe(y)
            last=U*y
            trace.update(q.to_bytes(4,"little"))
            peak=max(peak,sum(model.weights))
            gain=max(gain,model.loss[0]-min(model.loss[1:]))
        check(gain<=13*U**2)
        try:
            model.propose(dict(zip(names,prob,strict=True)))
        except ValueError:
            pass
        else:
            raise ValueError("horizon")
        out[mode]=dict(trace=trace.hexdigest(),peak=peak,ceiling=model.ceiling,
                       regret=model.loss[0]-min(model.loss[1:]),worst_prefix=gain,
                       brier_sum_ticks=model.loss,weights=model.weights)
    return out


if __name__=="__main__":
    fn=load(Path(sys.argv[1]))
    sys.stdout.buffer.write(wire(dict(domain=domain(fn),rejected=contract(fn),table=table(fn),horizon=horizon(fn))))
