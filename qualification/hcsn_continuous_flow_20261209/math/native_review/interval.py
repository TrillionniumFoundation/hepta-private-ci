"""Interval recheck of the six late decisions, treating the recorded F32/F64 inputs as exact."""
from check import auxiliary,parse,schedule,np,sys,os,Path,sha,json,HERE,K
from mpmath import iv
iv.dps=180
def enclose(x):
    a,b=float(x).as_integer_ratio()
    return iv.mpf(a)/b
def normalized(values):
    e=[iv.exp(enclose(v)) for v in values]
    norm=sum(e)
    return [v/norm for v in e]
zero=iv.mpf(0)
one=iv.mpf(1)
twice=2*iv.exp(one/20)
def unit(t):
    if t<=0:return zero
    if t>=1:return one
    assert t>0 and t<1
    def contact(s):
        u=1-iv.exp(-3*s/20)
        return u*u*(6+u*(u-4))
    a=contact(t)
    return a/(a+contact(1-t))
def strict_argmax(p):
    j=max(range(len(p)),key=lambda k:float(p[k].mid))
    assert all(p[j]>v for i,v in enumerate(p) if i!=j)
    return j
def move(p,target,i,j,a):
    total=p[i]+p[j]
    if any(total<=2*v for k,v in enumerate(p) if k not in (i,j)):return
    b=enclose(a)
    for k,v in enumerate(p):
        if k not in (i,j) and not total>=twice*v:
            assert total>2*v
            b*=unit(20*iv.log(total/(2*v)))
    D=(1-b)*iv.log(p[i]/p[j])+b*(target[i]-target[j])
    p[i]=total/(1+iv.exp(-D))
    p[j]=total/(1+iv.exp(D))

def ensure(c,p,q,steps):
    ids=c['core']; outside=[k for k in range(10) if k not in ids]
    assert q[ids[0]]>0 and strict_argmax(q) in outside and strict_argmax(p)==ids[0]
    mass=sum(q[i] for i in ids)
    w=[q[i]/mass for i in ids]
    R=enclose(c['R']); L=enclose(c['min_core_mass'])
    assert sum(p[i] for i in ids)>L and L>R>0
    assert all(abs(p[i]/w[a]-p[j]/w[b])<R/2
                for a,i in enumerate(ids) for b,j in enumerate(ids))
    lo=[x*(L-R) for x in w]
    hi=[x*(L+R) for x in w]
    assert all(lo[0]>h for h in hi[1:]) and all(lo[1]>p[i] for i in outside)
    threshold=2*lo[1]-hi[0]
    assert threshold>0
    for k in range(1,len(ids)):
        competitors=[hi[h] for h in range(1,len(ids)) if h!=k]+[p[h] for h in outside]
        assert all(lo[0]+lo[k]>twice*e for e in competitors)
    Q=[[one if j==k else zero for k in ids] for j in ids]
    for j,block in enumerate(schedule()):
        for m,pair in enumerate(block):
            if ids[0] not in pair: continue
            other=sum(pair)-ids[0]
            if other not in ids: continue
            assert steps[j,m]==1.
            k=ids.index(other)
            u=[(w[0]*a+w[k]*b)/(w[0]+w[k]) for a,b in zip(Q[0],Q[k])]
            Q[0]=u; Q[k]=u
    rho=enclose(c['rho'])+one/10**12
    for a in Q:
        for b in Q:
            assert sum(abs(x-y) for x,y in zip(a,b))/2<rho
    injection=zero
    for k in outside:
        if p[k]<threshold: continue
        assert p[k]>threshold
        want=q[k]/q[ids[0]]
        assert threshold>want*hi[0]
        u=unit(20*iv.log(1+(p[k]-threshold)/(2*lo[1])))
        gap=iv.log(p[k]/(want*lo[0]))
        assert gap>0
        injection+=u*gap/(4*w[0])
    margin=(1-rho)*R/2-injection
    assert margin>0
    return float(margin.a)

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    source=Path(sys.argv[2])
    assert sha(source)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    v,records=parse(source)
    _,t,_=auxiliary(Path(sys.argv[1]))
    docs=json.loads((HERE/'BARRIER.json').read_bytes())
    result=[]
    for seed,exact in t.items():
        steps=records[seed][3]['narrow'][0]
        for row in docs[str(seed)]['cases']:
            index=K+row['public_row']
            p=normalized(v[index])
            q=normalized(exact[index])
            target=[enclose(x) for x in exact[index]]
            for _ in range(row['pass_count']):
                for j,block in enumerate(schedule()):
                    for m,pair in enumerate(block):
                        move(p,target,*pair,steps[j,m])
            if 'certificate' in row:
                margin=ensure(row['certificate'],p,q,steps)
            else:
                assert strict_argmax(p)==strict_argmax(q)
                margin=None
            width=max(float(r.delta.b) for r in p)
            assert width<1e-30
            checked=dict(seed=seed,row=row['public_row'],step=row['pass_count'],
                         width=width,certified_gap=margin)
            result.append(checked)
            print(checked,flush=True)
    assert len(result)==6
    (HERE/'INTERVAL.json').write_text(json.dumps(dict(decimal_digits=iv.dps,records=result),indent=2,allow_nan=False)+'\n')

