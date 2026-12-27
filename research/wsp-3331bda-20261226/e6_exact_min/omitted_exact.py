"""Match every discarded coordinate to the actual integer verifier input."""
from source import *
from prepare import jobs,task
from cardinality import vzero

D=1<<54
PAIRS=((1,5),(2,6),(8,9))


def check_list(key,name,ray,K,primary):
    X,Z,hs=reference(key)
    rows,old,blob=task(key,name,ray,K)
    if rows:
        assert tag(' '.join(map(str,blob))+'\n')==primary['inputs']
    y,b,cap=ray
    Y=array(y)
    zero=[]
    for i in range(49):
        high=F()
        for w,(lo,hi) in zip(O[:,i],vzero(Y,Z,i),strict=True):
            high+=max((F(w)+lo)**2,(F(w)+hi)**2)
        zero.append(high)
    root=RAD**2-2*F(b)+sum(zero)-sum(F(w)**2 for w in O.flat)
    # A missing fifth-degree row must have its own two-state proof.
    allowed={(i,k)for i,k,v,ids in rows}
    bounds=[F()]*(K+1)
    cases=0
    for i in range(48):
        nxt=bounds.copy()
        for k in range(1,K+1):
            if (i,k) not in allowed:
                assert k==5 and audit['single_exact'](i,X,Z,hs)<0
                continue
            cases+=1
            for j in range(k,K+1):
                nxt[j]=max(nxt[j],bounds[j-k]+F(cap[i,k-1]))
        bounds=nxt
    assert cases==len(rows)
    assert root+bounds[-1]<0

    ids_all={j for j,column in enumerate(zip(*X)) if min(column)!=max(column)}
    codes={}
    for j in ids_all:
        for a in range(4):
            vals=[x[j]*v[a]for x,v in zip(X,Y,strict=True)]
            if any(vals):
                codes[j,a]=([floor(v*D)for v in vals],[ceil(v*D)for v in vals])
    diam={}
    for k in range(1,K+1):
        for t,r in PAIRS:
            d=sum(sorted(((a-b)**2 for a,b in zip(X[t],X[r],strict=True)),reverse=True)[:k])
            diam[k,t,r]=F(ceilroot(ceil(D*D*d)),D)

    def effect(j,ranges):
        terms=0
        for a in range(4):
            if (j,a) not in codes: continue
            low,high=codes[j,a]
            p=sum(min(0,low[t])for t in (0,3,4,7))
            q=sum(max(0,high[t])for t in (0,3,4,7))
            for (s,t),r in zip(PAIRS,ranges,strict=True):
                add=min(max(abs(low[jj]),abs(high[jj])) for jj in (s,t))
                error=(add*r+D-1)//D
                p+=max(min(low[t],0)+min(low[s],0),min(0,low[t]+low[s])-error)
                q+=min(max(high[t],0)+max(high[s],0),max(0,high[t]+high[s])+error)
            terms+=max(p*p,q*q)
        return F(terms,D*D)

    discarded=0
    minimum=F(1)
    count=0
    for i,k,target,ids in rows:
        assert target==cap[i,k-1] and ids==sorted(set(ids)) and set(ids)<=ids_all
        ranges=[min(D,ceil(D*F(77,100)*(abs(Z[s][i]-Z[t][i])+RAD*diam[k,s,t])))
                for s,t in PAIRS]
        prior=F(cap[i,k-2]) if k>1 else F()
        for j in ids_all-set(ids):
            slack=F(target)-prior-effect(j,ranges)*(zero[i]+F(target)+RAD**2)
            assert slack>0
            minimum=min(minimum,slack)
            discarded+=1
        count+=sum(comb(len(ids),j)for j in range(k+1))
    assert count==primary['audit']['supports']
    return dict(checked=discarded,smallest_slack=float(minimum)if discarded else None,
                supports=count,ceiling=float(root+bounds[-1]))


def main():
    doc=json.loads((HERE/'lower.json').read_bytes())
    assert all(digest(HERE/f)==v for f,v in doc['source'].items())
    result={}
    for key,name,ray,K in jobs():
        token=key+'/'+name
        result[token]=check_list(key,name,ray,K,doc['results'][token])
    return dict(results=result,source={f:digest(HERE/f) for f in ('omitted_exact.py','cardinality.py','lower.json')})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2))
