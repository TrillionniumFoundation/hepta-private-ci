"""Post-study experiments. Public pending states are enumerated explicitly."""
import itertools
import numpy as np
import json,sys
from pathlib import Path
from run import sources,as_written,delay,proposals,bp,bp_readout,decoder,summarize,digest,HERE
MARGIN=1.0001

def one_entry(pre,coeff,goal=MARGIN):
    # pre[j,q] includes the current state and queue q before the edit.
    terms=coeff[:,None]*np.maximum(pre,0.)
    margin=terms.sum(0)
    if margin.min()>=goal:return 0.,0
    choices=[]
    for j,g in enumerate(coeff):
        left=goal-(margin-terms[j])
        if g>0:
            need=left>0
            step=float(np.max(left[need]/g-pre[j,need]))
        elif g<0 and max(left)<=0:
            step=float(np.min(left/g-pre[j]))
        else:
            continue
        choices.append((abs(step),j,step))
    if not choices:return None
    _,j,step=min(choices)
    return step,j

def solve(e,d,y,all_v,refine):
    n=len(y)
    pre=(e@all_v).reshape(n,n,-1)
    c=d[1]-d[0]
    high=int(np.argmax(c));low=int(np.argmin(np.where(np.arange(n)==high,np.inf,c)))
    plus=([None,1.,2.,4.] if refine else [None])
    best=None
    for a,b in itertools.product(plus,repeat=2):
        dd=np.zeros_like(d)
        if a is not None:dd[1,high]=a-c[high]
        if b is not None:dd[1,low]=-b-c[low]
        v=c+dd[1]
        de=np.zeros_like(e)
        for x in range(n):
            step=one_entry(pre[:,x],v*(2*y[x]-1))
            if step is None:break
            amount,j=step
            de[j,x]=amount
        else:
            cost=np.linalg.norm(de)+np.linalg.norm(dd)
            if best is None or cost<best[0]:best=(cost,de,dd)
    if best is None:return None
    return best[1:]

def roll(E,seed,H):
    sample=E.generate(seed);P,R=sample['P'],sample['R']
    n,A=R.shape
    e,d=map(as_written,E.init_network(seed,n,A,H))
    arms,_=proposals(e,d,P,R,H)
    y=delay(P,R,H);goal=np.repeat(y,A**(H-1))
    v=E.observations(n,A,H)
    s,F=arms['dense'];I=e+s
    scores={'dense':arms['dense'],'sparse':arms['sparse'],'a':solve(e,d,y,v,False),'b':solve(e,d,y,v,True)}
    scores['bp_all']=bp(e,d,v,goal,True)
    for key,init in [('bp_identity',d),('bp_zero',d*0)]:
        _,u=bp(I,init,v,goal,False)
        scores[key]=(s,init+u-d)
    g0=E.gain(P,R,np.zeros_like(goal),H)
    best=E.ceiling(P,R,H)
    dead=(e@v<=0.).all(0)&(goal==1)
    result={}
    for key,v0 in scores.items():
        failed=v0 is None
        if failed:v0=arms['dense']
        de,dd=map(as_written,v0)
        ef,df=e+de,d+dd
        a=E.policy_actions(ef,df,n,A,H)
        reload=E.policy_actions(as_written(ef),as_written(df),n,A,H)
        gain=E.gain(P,R,a,H)
        z=df@np.maximum(ef@v,0.)
        words=int(np.count_nonzero(de)+np.count_nonzero(dd))
        if key in ('a','b') and not failed: assert words<=n+2*(key=='b')
        result[key]=dict(fallback=int(failed),misses=int((a!=goal).sum()),all_actions=int(np.array_equal(a,goal)),
          s=E.normalised_gain(gain,g0,best),storage_flips=int((a!=reload).sum()),
          minimum_gap=float(((z[1]-z[0])*(2*goal-1)).min()),
          fro=float(np.linalg.norm(de)+np.linalg.norm(dd)),words=words,absolute=max(float(abs(de).max()),float(abs(dd).max())),
          dead=int(dead.any()),dead_failure=int(dead.any() and np.any(a!=goal)),smaller_than_dense=int(np.linalg.norm(de)+np.linalg.norm(dd)<np.linalg.norm(s)+np.linalg.norm(F)-1.e-5))
    return result

def cg(e,d):
    # Independent row CG in a batch. Freeze a row after its residual vanishes.
    A=e@e.T
    x=d.copy()
    r=e.T-x@A
    p=r.copy()
    for _ in range(len(e)):
        rr=(r*r).sum(1)
        nz=rr>1.e-28
        if not nz.any():break
        ap=p@A
        u=np.divide(rr,(p*ap).sum(1),out=np.zeros_like(rr),where=nz)
        x+=u[:,None]*p
        r-=u[:,None]*ap
        beta=np.divide((r*r).sum(1),rr,out=np.zeros_like(rr),where=nz)
        p=r+beta[:,None]*p
    return x-d

def lowrank(N,seed,K):
    g=N.generate(K,seed)
    e,d=map(as_written,(g['enc'],g['dec']))
    arms,proof=decoder(e,d)
    u,s,v=np.linalg.svd(arms['rank1'],full_matrices=False)
    a,b=as_written(s[0]*u[:,0]),as_written(v[0])
    changed=np.outer(a,b)
    candidates=dict(full=as_written(arms['full']),cg=as_written(cg(e,d)),gd=as_written(bp_readout(e,d)),
                    rounded=as_written(arms['rank1']),factors=changed,repacked=as_written(changed))
    base=N.recovery_error(e,d);best=N.ceiling_error(e)
    out={}
    for k,x in candidates.items():
        z=N.recovery_error(e,d+x)
        out[k]=dict(loss=z,s=N.normalised_gain(base,z,best),floor_hits=int(abs(z-best)<1.e-8),
                    excess=z-best,numerical_rank=int(np.linalg.matrix_rank(x)),
                    writes=len(a)+len(b) if k=='factors' else int(np.count_nonzero(x)))
    return out
def main(root):
    N,E=sources(root)
    out=dict(seeds=[64,191],extra=True,
          pins={k:digest(HERE/k) for k in ['run.py','solvers.py','refine.py','REFINE.md','results.json']},
          horizon={},superposition={})
    for case,f,m,ns in [('superposition',lowrank,N,[1,2,4,8]),('horizon',roll,E,[1,2,4])]:
        for n in ns:
            trials=[f(m,s,n) for s in range(64,192)]
            out[case][n]=summarize(trials)
            print(case,n,'finished',file=sys.stderr,flush=True)
    print(json.dumps(out,allow_nan=False,separators=(',',':')))
if __name__=='__main__':main(Path(sys.argv[1]))
