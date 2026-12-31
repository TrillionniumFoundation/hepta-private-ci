"""Post-lock streams with paired feedback, checked sample paths on original HCSN."""
from pathlib import Path
import json,sys,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
import r8_slice as s
import r9_live as live
import r9_watch as watch
from r9_shift import LOCK,source,TEST,sha,need,f
SEED=int(sha(b'r9/post-lock/pcg64/v1\0'+bytes.fromhex(LOCK))[:8],16)
N=131072
B=8192
def predict(X,prior,W,L):
    n=X.shape[1]
    A=(X*prior[:,None])>0
    c=A[:,:48].sum(1)
    q=A[:,-16:].sum(1)
    k=7 if n==64 else 4
    z=A[:,-k:]@(1<<np.arange(k)[::-1])
    h=A[:,-16:-k].sum(1)
    if n==64:
        turns=(A[:,:47]!=A[:,1:48]).sum(1)
        center=turns-c*(48-c)//24
        group=sum((center>=i).astype('i8')for i in (-1,1,3))
        head=4*c+group
        prev=s.batch.predict(X,prior,W)
    else:
        head=17*c+A[:,-32:-16].sum(1)
        prev=[np.where(t[17*c+q],-prior,prior)for t in L]
    return prev,((head*(17-k)+h)<<k)+z
def direct(base,child,x,W,new,prior,answers):
    need(s.run.run(base,x,None)==answers[0],'parent')
    state=s.run.start(child)
    for u in x:state=live.step(child,state,u)
    old=live.query(child,state,bytes(6664))
    # Blank late slots still include the seed's legacy sign predicate.
    expected=prior
    if len(x)>64:
        c=sum(v==prior for v in x[:48]);q=sum(v==prior for v in x[-16:])
        if c<=20 and q<=8:expected=-prior
    need(expected==old,'naked prior')
    for w,y in zip([*W,new],answers[1:],strict=True):
        need(live.query(child,state,w)==y,'actual output')
    return state[1]
def witness(child,x,old,new):
    def trial(seq):
        st=s.run.start(child)
        k=0
        for v in seq:
            st=live.step(child,st,v)
            k=s.run.z.feed(k,v)
        prior=live.query(child,st,bytes(6664))
        y=s.shared.act(k,prior,old)
        need(live.query(child,st,old)==y,'same R8')
        return [k,prior,y,live.addresses(st[1],prior)[2],live.query(child,st,new)]
    base=trial(x)
    need(base[2]!=base[4],'switch')
    for i,j in itertools.product(range(48,57),range(57,60)):
        if x[i]==x[j]:continue
        y=x.copy();y[i],y[j]=y[j],y[i]
        alt=trial(y)
        if alt[:3]==base[:3]and alt[4]!=base[4]:
            return dict(positive_bits=''.join(str(int(t>0))for t in x),swap=[i,j],rows=[base,alt])
    return None
def main():
    need(__debug__ and N%B==0,'settings')
    base,child,seed=s.run.load()
    W=f.origin()
    z=source()
    new=live.install(W[-1],z['picks'])
    need(seed==W[0]and z['after']==sha(new),'identity')
    qa,qb=[np.array(s.run.patch.m.table(t))for t in (base,child)]
    need(np.array_equal(qa,np.array(json.loads((HERE/'r4_affine.json').read_bytes())[0])),'old')
    need(np.array_equal(qb,np.array(next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32))),'new')
    L=[np.array(s.shared.table(w))for w in W]
    rng=np.random.Generator(np.random.PCG64(SEED))
    stats={};example=None;tested=0
    for law in f.TRIALS+TEST:
        name,n,*_=law
        rows=[];hits=0;checks=0
        tracker=watch.Watch()
        hot=np.array(z['picks'][f.NAMES.index(n)])
        for j in range(N//B):
            truth,X=s.batch.roll(rng,law,B)
            a=s.batch.old.reference(X,qa);b=s.batch.old.reference(X,qb)
            prev,ix=predict(X,b,W,L)
            after=np.where(np.isin(ix,hot),-prev[-1],prev[-1])
            y=[a,*prev,after]
            ids=set(range(4)if not j else ())
            changes=np.flatnonzero(prev[-1]!=after)
            head=changes[:4-hits]
            hits+=len(head)
            ids.update(head.tolist())
            for i in sorted(ids):
                x=X[i].tolist()
                direct(base,child,x,W,new,int(b[i]),[int(y0[i])for y0 in y])
                if n==64 and example is None and i in head:example=witness(child,x,W[-1],new)
                checks+=1
            t=s.batch.old.grade(truth,prev[-1],after)
            tracker.add(B,t['repair'],t['damage'],t['original'])
            rows.append(np.stack([truth,*y]))
        truth,old,r6,v1,v2,v3=np.concatenate(rows,axis=1)
        grade=lambda a:s.batch.old.grade(truth,a,v3)
        tested+=checks
        stats[name]=dict(vs_original=grade(old),vs_r6=grade(r6),vs_r8=grade(v2),
             sampled=checks,sampled_changes=hits,first=tracker.first,verdict=tracker.decision())
        print(name,stats[name]['vs_r8']['net'],tracker.decision(),file=sys.stderr,flush=True)
    need(example is not None,'strict refinement')
    return dict(seed=SEED,n=N,batch=B,pcg='PCG64',lock=LOCK,official_paths=tested,
                log_scale=watch.S,bound=watch.BOUND,example=example,stats=stats)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
