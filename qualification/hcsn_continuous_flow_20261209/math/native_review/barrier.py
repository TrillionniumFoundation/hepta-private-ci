"""Fixed-order invariant boxes for the rare rows still outside the top-k certificates."""
from check import (auxiliary,parse,schedule,softmax,apply,smooth,np,sys,os,Path,
                   sha,json,HERE,top,K)
from subsets import nested
from itertools import combinations

def certify(p,q,steps):
    order=np.argsort(-p,kind='stable')
    for count in (2,3,4,5):
        C=order[:count]
        B=order[count:]
        if q.argmax() in C: continue
        i=C[0]
        w=q[C]/q[C].sum()
        L=p[C].sum()-1e-12
        if not (w[0]>w[1] and 2*w[1]>w[0]):continue
        initial=np.ptp(p[C]/w)
        A=np.eye(count)
        enabled=True
        for j,block in enumerate(schedule()):
            for m,pair in enumerate(block):
                if i not in pair:continue
                c=sum(pair)-i
                if c in C:
                    if steps[j,m]!=1.:enabled=False
                    s=int(np.flatnonzero(C==c)[0])
                    a=(w[0]*A[0]+w[s]*A[s])/(w[0]+w[s])
                    A[0]=a
                    A[s]=a
        if not enabled:continue
        rho=max(.5*sum(abs(A[a]-A[b])) for a,b in combinations(range(count),2))
        if rho>=1.:continue
        for R in np.geomspace(1e-8,1e-2,97):
            if initial+1e-12>=R/2 or L<=R:continue
            lo=w*(L-R); hi=w*(L+R)
            # These comparisons scale monotonically as the core mass grows.
            if lo[0]<=hi[1:].max()+1e-11 or lo[1]<=p[B].max()+1e-11:continue
            saturated=True
            for col in range(1,count):
                rest=max(np.delete(hi,[0,col]).max(initial=0),p[B].max())
                if lo[0]+lo[col]<=2*np.exp(.05)*rest+1e-11:saturated=False
            if not saturated:continue
            # Any outside transfer has to cross this barrier. Once it can occur,
            # the target conditional odds imply transfer into the core.
            threshold=2*lo[1]-hi[0]
            d=p[B]-threshold+1e-12
            candidates=B[d>0]
            if len(candidates):
                wanted=q[candidates]/q[i]
                if np.min(threshold-wanted*hi[0])<=1e-11:continue
                bound=smooth(20.*np.log1p(d[d>0]/(2*lo[1])))
                loggap=np.maximum(0.,np.log(p[candidates]/(wanted*lo[0])))+1e-12
                added=float(bound@loggap/(4*w[0]))
            else:added=0.
            if added+1.e-12<(1.-rho)*R/2:
                return dict(core=C.tolist(),largest_outside=float(max(p[B])),boundary=candidates.tolist(),
                            w=w.tolist(),min_core_mass=float(L),start_range=float(initial),
                            R=float(R),rho=float(rho),shock_bound=added,
                            admissible_shock=float((1-rho)*R/2))
    return None

def advance(x,t,steps):
    for j,pairs in enumerate(schedule()):
        for k,pair in enumerate(pairs):
            x,_=apply(x,t,pair,'narrow',steps[j,k])
    return x

def run(v,t,record,y):
    steps,first=record
    ii=np.flatnonzero(first[-1,K:]!=top(t))
    x=v[ii]; s=t[ii]
    for n in range(17):x=advance(x,s,steps)
    q=softmax(s,axis=1)
    allow,_=nested(softmax(x,axis=1),q)
    choose=(top(x)!=top(s))&allow[np.arange(len(x)),top(s)]
    ids=ii[choose]
    x=x[choose]; s=s[choose]
    active=list(range(len(ids)))
    cases=[]
    n=17
    while active and n<=2048:
        for j in list(active):
            if x[j].argmax()==s[j].argmax():
                d=dict(state='agrees_permanently')
            else:
                cert=certify(softmax(x[j]),softmax(s[j]),steps)
                if not cert:continue
                d=dict(state='different_permanently',certificate=cert)
            cases.append(dict(public_row=int(ids[j]),pass_count=n,**d))
            active.remove(j)
        if not active:break
        x=advance(x,s,steps);n+=1
    matched_targets=int(sum(top(s)==y[ids]))
    return dict(unresolved_at_17=len(ids),cases=cases,remaining=len(active),targets_correct=matched_targets)

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    source=Path(sys.argv[2])
    assert sha(source)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    v,records=parse(source)
    y,target,_=auxiliary(Path(sys.argv[1]))
    initial=json.loads((HERE/'SUBSETS.json').read_bytes())
    out={}
    for seed,t in target.items():
        out[seed]=run(v[K:],t[K:],records[seed][3]['narrow'],y[K:])
        snap=initial[str(seed)]['snapshots']['17']
        r=out[seed]
        assert sorted(v['public_row'] for v in r['cases'])==snap['not_certified']
        assert r['remaining']==0 and r['targets_correct']==len(r['cases'])
        caught=sum(v['state']=='agrees_permanently' for v in r['cases'])
        r['limiting_correct']=snap['fixed_winner_correct']+caught
        r['limiting_disagreement']=snap['target_winner_outside']+len(r['cases'])-caught
        print(seed,out[seed],flush=True)
    (HERE/'BARRIER.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

