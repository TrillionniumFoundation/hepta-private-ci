"""Selected linear head: source-aware additive statistics and input-space deployment."""
from dataclasses import dataclass
from itertools import product
from statistics import median
from time import perf_counter_ns as clock
import sys
import numpy as np

from cell_kernel import fit,normalize,residual
from kernel_trial import setup,build,score
from massive_cell import respond
from massive_guard import gate,support
from massive_panel import body,digest,require

SETTINGS=("linear",.0625,1,.5)
D,C=63,60


@dataclass(frozen=True)
class Moments:
    gram:np.ndarray
    rhs:np.ndarray
    counts:np.ndarray

    def combine(self,other,sign=1):
        require(type(sign) is int and sign in (1,-1),"operation")
        counts=self.counts+sign*other.counts
        require((counts>=0).all(),"negative support")
        return Moments(self.gram+sign*other.gram,self.rhs+sign*other.rhs,counts)

    def solve(self):
        require(np.isfinite(self.gram).all() and np.isfinite(self.rhs).all(),"finite inputs")
        return SETTINGS[3]*np.linalg.solve(self.gram+SETTINGS[1]*np.eye(D),self.rhs)


def collect(z,y,p):
    u=normalize(z)
    target=residual(z,y,p,SETTINGS[2])
    return Moments(u.T@u,u.T@target,np.bincount(y.astype(np.int64),minlength=C))


def apply(x,p,h):
    return x@p+normalize(x)@h


def partition(demo,x,p):
    rows,y=demo.admit(15,7)
    peers=demo.peers[rows]
    flags=demo.supporters[rows]
    groups={}
    for bit,subset in product((1,2,4,8),range(1,8)):
        chosen=(peers==bit)&(flags==subset)
        if chosen.any():
            groups[bit,subset]=collect(x[rows[chosen]],y[chosen],p)
    require(sum(int(g.counts.sum()) for g in groups.values())==len(y),"partition")
    return groups


def aggregate(groups,peers,sources):
    require(type(peers) is int and 0<=peers<=15 and type(sources) is int and 0<=sources<=7,"mask")
    state=Moments(np.zeros((D,D)),np.zeros((D,C)),np.zeros(C,np.int64))
    for (bit,subset),part in groups.items():
        if peers&bit and sources&subset:
            state=state.combine(part)
    return state


def verify(data,demo,dev,owner):
    p=data.p
    parts=partition(demo,data.x,p)
    all_users=aggregate(parts,15,7)
    raw=respond(dev@p,owner)
    traces=[]
    weights_error=score_error=0.
    for peers,sources in product(range(16),range(8)):
        now=aggregate(parts,peers,sources)
        diff=all_users
        for (bit,subset),g in parts.items():
            if not (peers&bit and sources&subset):
                diff=diff.combine(g,-1)
        if peers and sources:
            keep,targets=demo.admit(peers,sources)
        else:
            keep=targets=np.empty(0,dtype=int)
        expected=fit(data.x[keep],targets,p,SETTINGS)
        desired=expected.u.T@expected.alpha
        weights_error=max(weights_error,float(abs(now.solve()-desired).max()),
                          float(abs(diff.solve()-desired).max()))
        live=support(targets)
        ref=expected.scores(dev)
        pred=gate(raw,respond(ref,owner),live)
        for candidate in (now,diff):
            require(np.array_equal(candidate.counts,np.bincount(targets,minlength=C)),"counts")
            value=apply(dev,p,candidate.solve())
            score_error=max(score_error,float(abs(value-ref).max()))
            require(np.array_equal(gate(raw,respond(value,owner),live),pred),"decision")
        traces.append([peers,sources,len(keep),int(live.sum()),digest(pred.tolist())])
    require(max(weights_error,score_error)<1e-9,"equivalence")
    per=(D*(D+1)//2+D*C+C)*8
    return dict(masks=len(traces),nonempty=sum(bool(r[2]) for r in traces),
                status=digest(traces),buckets=[[a,b,int(g.counts.sum())] for (a,b),g in parts.items()],
                weights=weights_error,scores=score_error,per_bytes=per,total_bytes=per*len(parts),
                deployed_bytes=D*C*8)


def time_selected(args,choice):
    z,y,p,x,_,_=args
    methods=("primal","kernel","bp","ridge")
    ref=fit(z,y,p,SETTINGS).scores(x)
    times={k:[] for k in methods}
    for i in range(32):
        j=i%len(methods)
        for method in methods[j:]+methods[:j]:
            t=clock()
            model=collect(z,y,p).solve() if method=="primal" else build(method,z,y,p,choice)
            u=clock()
            out=apply(x,p,model) if method=="primal" else score(model,x)
            v=clock()
            if method in ("primal","kernel"):
                require(abs(out-ref).max()<1e-9,"timed scores")
            times[method].append([u-t,v-u,v-t])
    med={k:list(map(median,zip(*v,strict=True))) for k,v in times.items()}
    return dict(samples_ns=times,medians_ns=med,loops=32,numpy=np.__version__)


def main():
    task,data,demo,choice,_,_,_,args=setup()
    require(tuple(choice["full"]["params"])==SETTINGS,"frozen winner")
    if sys.argv[1:]==["bench"]:
        output=time_selected(args,choice)
    else:
        require(not sys.argv[1:],"arguments")
        output=verify(data,demo,args[3],task.owner)
    sys.stdout.buffer.write(body(output)+b"\n")


if __name__=="__main__":
    main()
