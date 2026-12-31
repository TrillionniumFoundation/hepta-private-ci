"""New synthetic streams with exact action comparisons on the installed parent and child."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_release import f,c,ALL,live,next_table,source,sha,need
import r10_load as release
import r9_artifact as prior
import r9_slice as sim
import r9_watch as watch
import numpy as np
s=sim.s
N=131072
B=8192
SEED=int(sha(b'r10/paired/pcg64/v1\0'+bytes.fromhex(release.DATA))[:8],16)
def main():
    need(__debug__ and N%B==0,'settings')
    base,child,seed=s.run.load()
    W=f.origin()
    old,new=prior.load(child),release.load(child)
    q=release.receipt()
    need(seed==W[0]and sha(new)==q['after'],'identity')
    init=source()['picks']
    final=next_table(init,q['changed'])
    qa,qb=[np.array(s.run.patch.m.table(t))for t in (base,child)]
    need(np.array_equal(qa,np.array(json.loads((HERE/'r4_affine.json').read_bytes())[0])),'old')
    need(np.array_equal(qb,np.array(next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32))),'new')
    L=[np.array(s.shared.table(w))for w in W]
    rng=np.random.Generator(np.random.PCG64(SEED))
    stats={};tested=0
    for law in ALL:
        name,n,*_=law
        rows=[];hits=0;checks=0
        tracker=watch.Watch()
        i=f.NAMES.index(n)
        warm=np.array(init[i])
        hot=np.array(final[i])
        delta=np.array(q['changed'][i])
        for j in range(N//B):
            truth,X=s.batch.roll(rng,law,B)
            a=s.batch.old.reference(X,qa);b=s.batch.old.reference(X,qb)
            prev,ix=sim.predict(X,b,W,L)
            before=np.where(np.isin(ix,warm),-prev[-1],prev[-1])
            after=np.where(np.isin(ix,hot),-prev[-1],prev[-1])
            need(np.array_equal(before!=after,np.isin(ix,delta)),'delta')
            ids=set(range(4)if not j else ())
            chosen=np.flatnonzero(before!=after)[:4-hits]
            hits+=len(chosen)
            ids.update(chosen.tolist())
            for k in sorted(ids):
                x=X[k].tolist()
                answers=[int(v[k])for v in (a,*prev,before)]
                cur=sim.direct(base,child,x,W,old,int(b[k]),answers)
                need(live.act(cur,int(b[k]),new)==after[k],'new action')
                checks+=1
            t=s.batch.old.grade(truth,before,after)
            tracker.add(B,t['repair'],t['damage'],t['original'])
            rows.append(np.stack([truth,a,prev[0],prev[-1],before,after]))
        truth,a,r6,v2,v3,v4=np.concatenate(rows,axis=1)
        grade=lambda v:s.batch.old.grade(truth,v,v4)
        tested+=checks
        stats[name]=dict(original=grade(a),vs_r6=grade(r6),vs_r8=grade(v2),vs_r9=grade(v3),
                 paths=checks,changed=hits,verdict=tracker.decision(),first=tracker.first)
        print(name,stats[name]['vs_r9']['net'],tracker.decision(),file=sys.stderr,flush=True)
    return dict(source=release.DATA,seed=SEED,paths=tested,n=N,batch=B,stats=stats)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
