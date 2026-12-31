"""New fixed-seed draws and official CPU step checks on every released field."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_slice as batch
import r8_receipt as receipt
import r8_long as shared
import r6_runtime as run
from r7_core import sha,need
SEED=int(sha(b'r8/dev/v1\0'+bytes.fromhex(receipt.LOCK))[:8],16)
N=524288
B=8192
def predict(X,prior,fields):
    v=batch.predict(X,prior,fields)
    if X.shape[1]==64:return v
    A=(X*prior[:,None])>0
    c=A[:,:48].sum(1);q=A[:,-16:].sum(1)
    return [np.where(np.array(shared.table(w))[17*c+q],-prior,prior)for w in fields]
def query(cell,state,w):
    prior=run.query(cell,state,None)
    return shared.act(state[1],prior,w)
def main():
    need(__debug__ and N%B==0,'settings')
    base,child,seed=run.load()
    W,_=receipt.installed(receipt.source())
    need(seed==W[0]and len(W)==3,'activation')
    qa,qb=map(lambda z:np.array(run.patch.m.table(z)),(base,child))
    need(np.array_equal(qa,np.array(json.loads((HERE/'r4_affine.json').read_bytes())[0])),'old')
    need(np.array_equal(qb,np.array(next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32))),'new')
    rng=np.random.Generator(np.random.PCG64(SEED))
    stats={};steps=checks=0
    for law in receipt.c.r.LAWS:
        name,t,*_=law
        result=[];take=[0]*3;tested=0
        for j in range(N//B):
            truth,X=batch.roll(rng,law,B)
            a=batch.old.reference(X,qa);b=batch.old.reference(X,qb)
            out=predict(X,b,W);ys=[a,*out]
            result.append(np.stack([truth,*ys]))
            ids=set(range(8)if j==0 else ())
            for k in range(3):
                chosen=np.flatnonzero(ys[k]!=ys[k+1])[:6-take[k]]
                take[k]+=len(chosen)
                ids.update(chosen.tolist())
            for i in sorted(ids):
                x=X[i].tolist()
                need(run.run(base,x,None)==a[i],'parent check')
                state=run.start(child)
                for sign in x:state=run.feed(child,state,sign)
                need(run.query(child,state,None)==b[i],'child check')
                need(all(query(child,state,w)==v[i]for w,v in zip(W,out)),'action check')
                tested+=1;checks+=5;steps+=2*t+5
        truth,old,r6,v1,v2=np.concatenate(result,axis=1)
        grade=lambda a,b:batch.old.grade(truth,a,b)
        stats[name]=dict(previous=[grade(r6,v1),grade(v1,v2)],cumulative=grade(r6,v2),
            original=grade(old,v2),take=take,official_streams=tested)
        print(name,[x['net']for x in stats[name]['previous']],stats[name]['cumulative']['net'],file=sys.stderr,flush=True)
    return dict(seed=SEED,n=N,batch=B,pcg='PCG64',official_steps=steps,
                official_checks=checks,fields=list(map(sha,W)),stats=stats)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
