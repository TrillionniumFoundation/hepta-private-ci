"""Independent synthetic smoke. No per-example observations or actions saved."""
from pathlib import Path
import sys,hashlib,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r6_runtime as run
import r5_live as live
import r5_check as chk
SEED=2994629306
N=16384
def reference(X,q):
    A=B=np.full((len(X),2),.5)
    for s in [*X.T,np.zeros(len(X),'i1')]:
        v=q[1+s]
        B=v[:,0]*B+v[:,1]*A+v[:,2]
        A=v[:,3]*A+v[:,4]
    return np.where(B[:,0]>B[:,1],1,-1).astype('i1')
def grade(z,old,new):
    a=old==z;b=new==z
    return dict(original=int(a.sum()),final=int(b.sum()),damage=int((a&~b).sum()),
        repair=int((b&~a).sum()),net=int(b.sum()-a.sum()),
        action_sha256=hashlib.sha256(new.tobytes()).hexdigest())
def main():
    if not __debug__:raise RuntimeError('enable assertions')
    base,child,w=run.load()
    delta=run.data('r6_delta.json',run.DELTA)
    restored=run.patch.apply(child,delta,True)
    assert restored.dumps()==base.dumps()
    qa=np.array(run.patch.m.table(base))
    qb=np.array(run.patch.m.table(child))
    assert np.array_equal(qa,np.array(json.loads((HERE/'r4_affine.json').read_bytes())[0]))
    assert np.array_equal(qb,np.array(next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32)))
    rng=np.random.default_rng(SEED)
    stats={};steps=0;checks=0;changed=0
    for name,t,p,h,sw in r.LAWS:
        truth=(2*rng.integers(2,size=N)-1).astype('i1')
        X=np.empty((N,t),'i1')
        for j in range(t):
            if j in sw:truth=-truth
            elif h and j:truth=np.where(rng.integers(8,size=N)<h,-truth,truth)
            X[:,j]=np.where(rng.integers(20,size=N)<p,truth,-truth)
        old=reference(X,qa);new=reference(X,qb)
        actions=np.empty(N,'i1')
        for j,row in enumerate(X.tolist()):
            s=0
            for o in row:s=live.feed(s,o)
            q=live.act(s,int(new[j]),w)
            c=row[:48].count(1);d=sum(u!=v for u,v in zip(row[:47],row[1:48]))
            a=row[-16:].count(1);b=sum((v==1)<<i for i,v in enumerate(row[-1:-5:-1]))
            chk.direct(s,t,c,chk.group(c,d),a,b,int(new[j]),w)
            actions[j]=q
        ids=list(range(16))
        for mask in (old!=new,old!=actions):
            ids.extend(np.flatnonzero(mask)[:4].tolist())
        for i in sorted(set(ids)):
            x=X[i].tolist()
            assert run.run(base,x,None)==old[i]
            assert run.run(child,x,None)==new[i]
            assert run.run(child,x,w)==actions[i]
            assert run.run(restored,x,None)==old[i]
            steps+=4*(t+1);checks+=4;changed+=int(old[i]!=actions[i])
        stats[name]=dict(after_change=grade(truth,old,actions),bare_child=grade(truth,old,new))
        print(name,stats[name]['after_change']['net'],file=sys.stderr,flush=True)
    return dict(seed=SEED,n=N,stats=stats,actual_steps=steps,actual_checks=checks,
                changed_examples=changed,weight_sha256=hashlib.sha256(w).hexdigest())
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
