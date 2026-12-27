"""Diagnostic witnesses at the certified minimum number of off-tree changes."""
from cover import *


def attempt(t,selected,active,keep,mode):
    current=selected.copy()
    numbers=0
    for _ in range(32):
        use=list(range(t.n))
        for h in current:
            use+=t.spans[h]
        A=t.A[use][:,active]
        norm=np.linalg.norm(A,axis=1)
        b=t.b[use]+float(PAD)
        live=norm>0
        if np.any((~live)&(b>0)):
            break
        try:
            q,info=na.solve(A[live]/norm[live,None],b[live]/norm[live],mode)
        except (RuntimeError,np.linalg.LinAlgError):
            break
        numbers+=info.get('calls',0)
        if np.linalg.norm(q)>float(CAP)-float(NOISE) or not np.isfinite(q).all():
            break
        d=np.zeros(151)
        d[active]=q
        gap=t.A@d-t.b
        if gap[:t.n].min()<float(NOISE):
            break
        gap[:t.n]=10
        for h in keep|set(current):
            if h in t.spans:
                if h in current and min(gap[t.spans[h]])<0:
                    return None
                gap[t.spans[h]]=10
        j=int(gap.argmin())
        if gap[j]>0:
            return d,current,numbers
        current.append(t.id[j])
    return None


def small(t,baseline):
    adding=baseline['add']
    d=t.probe(adding,float(PAD))
    diff,proof=audit(t.p,t.states,t.tree,d)
    require(proof==baseline['receipt'],'original')
    keep={t.keys.index(h) for h in diff}
    active=np.flatnonzero(d).tolist()
    a=0
    while True:
        for j in sorted(active,key=lambda j:(abs(d[j]),j)):
            a+=1
            sub=[k for k in active if k!=j]
            z=attempt(t,adding,sub,keep,'direct')
            if z is not None:
                d,adding,_=z
                active=np.flatnonzero(d).tolist()
                break
        else:
            break
    found,rec=audit(t.p,t.states,t.tree,d)
    require(diff==found and rec['words']<=147,'word limit or preservation')
    arms=dict(direct=rec,bp=None)
    q=attempt(t,adding,active,keep,'bp')
    if q is not None:
        z,selected,calls=q
        seen,bp=audit(t.p,t.states,t.tree,z)
        require(seen==diff and bp['words']<=147,'BP result')
        arms['bp']=dict(**bp,protected=selected,calls=calls)
    return dict(active=active,protected=adding,arms=arms,attempts=a,changed=sha(pack(sorted(diff))))


def trim():
    worlds,paths=routes()
    indiv=json.loads((HERE/'collateral.json').read_bytes())['worlds']
    cov=json.loads((HERE/'cover.json').read_bytes())['rows']
    out={}
    for i in TARGET:
        k=str(i)
        t=Task(worlds[i],paths[i],indiv[k]['rows'])
        row=small(t,cov[k]['witness'])
        print(i,row['arms'],row['attempts'],flush=True)
        out[k]=row
    return dict(rows=out,sources={k:sha((HERE/k).read_bytes()) for k in ('pareto.py','cover.json','PARETO.md')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    arg=ap.parse_args()
    dest=HERE/'pareto.json'
    raw=pack(trim())+b'\n'
    if arg.check:
        require(raw==dest.read_bytes(),'replay')
    else:
        with dest.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
