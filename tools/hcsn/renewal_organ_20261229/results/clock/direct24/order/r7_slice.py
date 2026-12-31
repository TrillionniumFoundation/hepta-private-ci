"""Fixed-seed synthetic diagnostic of the installed fields, independent of the optimizer."""
from pathlib import Path
import sys,hashlib,json,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_trial as old
import r6_runtime as run
import r7_core as c
import r7_verify as audit
from r7_core import need,sha
SEED=int(sha(b'r7/dev/v1\0'+bytes.fromhex(audit.LOCK))[:8],16)
N=262144
BATCH=8192
def roll(rng,law,n):
    name,t,p,h,sw=law
    truth=(2*rng.integers(2,size=n)-1).astype('i1')
    X=np.empty((n,t),'i1')
    for j in range(t):
        if j in sw:truth=-truth
        elif h and j:truth=np.where(rng.integers(8,size=n)<h,-truth,truth)
        X[:,j]=np.where(rng.integers(20,size=n)<p,truth,-truth)
    return truth,X
def predict(X,prior,fields):
    A=(X*prior[:,None])>0
    count=A[:,:48].sum(1)
    turns=(A[:,:47]!=A[:,1:48]).sum(1)
    k=turns-count*(48-count)//24
    b=sum((k>=j).astype(np.int64)for j in (-1,1,3))
    q=A[:,-16:].sum(1)
    if X.shape[1]!=64:
        need(X.shape[1]in (96,128),'stream')
        answer=np.where((count<=20)&(q<=8),-prior,prior)
        return [answer for w in fields]
    z=A[:,-4:]@np.array([8,4,2,1])
    ix=((4*count+b)*17+q)*16+z
    return [np.where((np.frombuffer(w,dtype='u1')[ix//8]>>(ix%8))&1,-prior,prior)for w in fields]
def live():
    a,b,w=run.load()
    need(sha(w)==c.ROOT,'active field')
    ctrl=audit.Controller(c.Case())
    with tempfile.TemporaryDirectory(prefix='r7_flow_')as folder:
        log=audit.log
        q=log.connect(Path(folder)/'field.db')
        log.create(q)
        active=[w]
        for ppm,slack in ((25,20),(60,0),(80,20)):
            token=log.view(q)[:4]
            need(ctrl.handle(q,token,ppm,slack)=='updated','dispatch')
            h,s=log.check(q)
            active.append(h[4])
        for w in active[-2::-1]:
            audit.fault.write(ctrl.log,q,'undo')
            need(log.check(q)[0][4]==w,'undo')
        q.close()
    return a,b,active
def main():
    need(__debug__ and N%BATCH==0,'settings')
    a,b,W=live()
    qa,qb=map(lambda z:np.array(run.patch.m.table(z)),(a,b))
    need(np.array_equal(qa,np.array(json.loads((HERE/'r4_affine.json').read_bytes())[0])),'original')
    need(np.array_equal(qb,np.array(next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32))),'modified')
    stats={};steps=tests=0
    rng=np.random.Generator(np.random.PCG64(SEED))
    for law in c.r.LAWS:
        name,t,*_=law
        result=[];take=[0]*4;tested=0
        for batch in range(N//BATCH):
            truth,X=roll(rng,law,BATCH)
            base=old.reference(X,qa)
            child=old.reference(X,qb)
            out=predict(X,child,W)
            ys=[base,*out]
            result.append(np.stack([truth,*ys]))
            # Selection by input order and action changes only, never correctness.
            ids=set(range(8)if not batch else ())
            for j in range(4):
                take_now=np.flatnonzero(ys[j]!=ys[j+1])[:6-take[j]]
                take[j]+=len(take_now)
                ids.update(take_now.tolist())
            for i in sorted(ids):
                ops=X[i].tolist()
                need(run.run(a,ops,None)==base[i],'original Stem')
                state=run.start(b)
                for o in ops:state=run.feed(b,state,o)
                need(run.query(b,state,None)==child[i],'child Stem')
                need(all(run.query(b,state,w)==y[i]for w,y in zip(W,out)),'installed action')
                steps+=2*t+6;tests+=6;tested+=1
        truth,base,r6,a1,a2,a3=np.concatenate(result,axis=1)
        seq=[base,r6,a1,a2,a3]
        if t!=64:need(all(np.array_equal(r6,v)for v in seq[2:]),'unchanged long')
        stats[name]=dict(vs_prior=[old.grade(truth,base,x)for x in seq[1:]],
            vs_previous=[old.grade(truth,x,y)for x,y in zip(seq[1:],seq[2:])],
            vs_r6=old.grade(truth,r6,a3),official_streams=tested,change_quota=take)
        print(name,stats[name]['vs_prior'][-1]['net'],stats[name]['vs_r6']['net'],file=sys.stderr,flush=True)
    return dict(seed=SEED,n=N,batch=BATCH,pcg='PCG64',official_steps=steps,
                official_checks=tests,fields=list(map(sha,W)),stats=stats)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
