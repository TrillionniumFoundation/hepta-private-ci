"""Optional real-valued whole-plan equivalence proof over sealed E6 features."""
import run as rr
from verify import actor,train,np,e,check,sha,pack,HERE,ALL
import serve,cert,margin
from fractions import Fraction as F

def difference(a,b):
    check(a.shape==b.shape,'distance')
    return sum((F(float(x))-F(float(y)))**2 for x,y in zip(a.flat,b.flat,strict=True))

def radius(x,legal,chosen,net,indices):
    """Return the minimum of exact squared radii and lower margins."""
    check(len(x)==len(legal)==len(chosen)>0,'states')
    w,dw=cert.dyad(np.column_stack((net['w1'],net['b1'])))
    u,du=cert.dyad(np.column_stack((net['w2'],net['b2'])))
    norm=(u[:,:-1]*u[:,:-1]).sum(axis=1)
    k=max(4*max(norm[:3]),norm[3])
    check(k>0,'response')
    pos,neg=np.maximum(u,0).T,np.minimum(u,0).T
    s=margin.S
    g=s*du
    query,dx=cert.dyad(np.column_stack((x,np.ones(len(x)))))
    pre=query@w.T
    nx=(query[:,indices]**2).sum(axis=1)
    limit=slack=None
    fail=0
    for row,ok,a,n in zip(pre,legal,chosen,nx,strict=True):
        check(ok[a],'action')
        t=[margin.interval(z,dx*dw) for z in row]+[(s,s)]
        lower,upper=(np.array(side,dtype=object) for side in zip(*t))
        b=lower@pos+upper@neg
        h=upper@pos+lower@neg
        check(-700*g<b[3]<=h[3]<700*g,'clipping')
        tail_lo=margin.interval(b[3],2*g)[0]*du
        tail_hi=margin.interval(h[3],2*g)[1]*du
        low=[0,*b[:3],-tail_hi,tail_lo]
        high=[0,*h[:3],-tail_lo,tail_hi]
        gap=min(low[a]-high[i] for i in range(6) if i!=a and ok[i])
        slack=min(slack,gap) if slack is not None else gap
        if gap<=0:
            fail+=1
        elif n:
            q=F(int(gap*dx)**2,s*s*int(k)*int(n))
            if limit is None or q<limit:
                limit=q
    if fail:
        limit=F(0)
    check(limit is not None,'unbounded')
    return limit,F(int(slack),g),fail

def evaluate(actors,cohort):
    selected=[(tag,mode,'solve') for tag,mode,method in serve.CASES if method=='solve']
    columns={tag:train.COLUMNS[i] for i,tag in enumerate(train.GROUPS)}
    samples={k:[] for k in selected}
    fingerprints={k:[] for k in selected}
    for p in cohort:
        tree=serve.Tree(p,actors)
        for k in selected:
            tag,mode,method=k
            path=tree.walk(k)
            fingerprints[k].append(sha(pack(sorted(path.items()))))
            for state,a in path.items():
                x,flag,recovery=tree.encode(tag,mode,state)
                samples[k].append((x,tree.mask[state],a))
    out={}
    for k in selected:
        tag,mode,method=k
        idx=columns[tag]
        x,legal,chosen=map(np.asarray,zip(*samples[k]))
        net=actors[tag]['solve'].network
        r,g,miss=radius(x,legal,chosen,net,idx)
        w=net['w1'][:,idx]
        ds={name:difference(actors[tag][name].network['w1'][:,idx],w) for name in ALL}
        out[tag+'/'+mode]=dict(states=len(x),uncertified=miss,plans=sha(pack(fingerprints[k])),
                   min_gap=cert.outward(g,False),radius2=cert.outward(r,False),
                   distance2={n:cert.outward(v,True) for n,v in ds.items()},
                   proved=[n for n,v in ds.items() if v<r])
    return out

def main():
    raw,receipt,data=rr.load(HERE)
    actors,checked=rr.verify.verify(data)
    check(pack(checked)==pack({k:receipt[k] for k in checked}),'source')
    results=e.json.loads((HERE/'results.json').read_bytes())
    check(sha(raw)==results['seal'],'sealed')
    cohort=e.worlds.sample(serve.TEST,512,'autograd')
    check(sha(pack(cohort))==results['worlds'],'worlds')
    proof=evaluate(actors,cohort)
    for tag,r in proof.items():
        r['machine_plan_agreement']=[n for n in ALL
                         if not results['results'][tag+'/'+n]['diagnostics'][3]]
    record=dict(proof=proof,seal=sha(raw),worlds=results['worlds'],
                source=sha((HERE/'behavior.py').read_bytes()),policy=sha((HERE/'BEHAVIOR.md').read_bytes()),
                interval=sha((rr.prepare.PROTECT/'margin.py').read_bytes()))
    print(pack(record).decode())

if __name__=='__main__':
    main()
