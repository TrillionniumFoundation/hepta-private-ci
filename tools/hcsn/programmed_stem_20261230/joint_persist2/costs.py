from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

"""Gate costs on a common, already used R2 panel. No fresh evaluation seeds."""
from batch import *
from statistics import median

def examples(fields,cells):
    # Earlier PST1 development rows, both an example where adjacent counts
    # discard information and a check independent of the new score panel.
    taskspec=tasks.HELDOUT_SCENARIOS[0]
    seeds=[107818252000663,107818252000252]
    x=np.array([tasks.episode(taskspec,seed,1)[0][:,0] for seed in seeds],dtype='i1')
    states=compact(cells,x)[0]
    info=read_stream(fields,x)
    scores,m=decide(fields,"hcsn",model.features(states),info)
    desc=np.column_stack((x.sum(axis=1),(x[:,1:]*x[:,:-1]).sum(axis=1),x[:,-1]))
    need(np.array_equal(desc[0],desc[1]))
    need(np.all((scores["prior"]<0)&(scores["prior"]>=-.25)&(states[:,3]<0)))
    need(m["exact"][0]!=m["exact"][1] and m["count"][0]==m["count"][1])
    return dict(seeds=seeds,summary=desc.tolist(),log_odds=info["ratio"].tolist(),
            fast=scores["prior"].tolist(),ready=states[:,3].tolist(),
            adaptive=m["exact"].tolist(),count=m["count"].tolist())

def benchmark(cells,fields):
    x=np.array([tasks.episode(tasks.HELDOUT_SCENARIOS[3],14310000+i,1)[0][:,0]
                for i in range(128)],dtype="i1")
    n,h=x.shape
    need(n==h==128)
    u=compact(cells,x)[0]
    m=model.features(u)
    weak=abs(model.score(fields["hcsn_prior"],m))<=.25
    y=abs(m[:,3]*float(fields["hcsn_switch"][1,25])*2)>=.25
    odds=fields["reduction"][:4].astype("f8")
    reference=read_stream(fields,x)
    _,truth=decide(fields,"hcsn",m,reference)
    truth["packed"]=truth["exact"]
    def run(name):
        before=time.perf_counter_ns()
        if name=="exact":s=evidence(fields,x)
        if name=="count":
            c=Small(n)
            for obs in x.T:c.push(obs)
        if name=="packed":
            data=np.zeros((n,h//8),dtype='u1')
            for j,obs in enumerate(x.T):data[:,j//8]|=(obs>0).astype('u1')<<(j%8)
        if name in ("log16","guard"):
            q=Log16(fields,n)
            for obs in x.T:q.push(obs)
        middle=time.perf_counter_ns()
        if name=="packed":
            restored=2*np.unpackbits(data,axis=1,bitorder="little").astype("i1")-1
            s=evidence(fields,restored)
        if name in ("packed","exact"):gate=weak&(s.sum(axis=2)@odds>=0)
        if name=="count":gate=weak&(c.ratio()>=np.log(3.))
        if name=="zero":gate=weak&y
        if name=="log16":gate=weak&(q.ratio()>=np.log(3.))
        if name=="guard":gate=weak&(q.ratio()>np.log(3.)+q.error())
        after=time.perf_counter_ns()
        need(np.array_equal(gate,truth[name]))
        return [middle-before,after-middle]
    names=["exact","log16","guard","count","packed","zero"]
    trials={k:[] for k in names}
    for r in range(8):
        order=names[r%6:]+names[:r%6]
        for k in order:
            z=run(k)
            if r:trials[k].append(z)
    return dict(n=n,h=h,repeats=7,ns=trials,
                total_ns={k:median(sum(z) for z in v) for k,v in trials.items()})
if __name__=="__main__":
    cells=load();fields=consume(cells)
    print(json.dumps(dict(counterexample=examples(fields,cells),timings=benchmark(cells,fields)),
                    sort_keys=True,separators=(",",":"),allow_nan=False))
