"""Retain full admissible sets, not only their first member."""
from minimize import HERE, training, Suite, stream, pack, solve, indices, json, sys, np, hashlib
from prove import solve as exact

def trim(edges):
    # Process smaller edges first. A retained subset makes a larger edge
    # redundant in every possible hitting set.
    pool=[]
    for m in sorted(edges,key=lambda x:(x.bit_count(),x)):
        if any(m&n==n for n in pool):continue
        pool.append(m)
    return pool

def field(x,y):
    rows=list(stream(x))
    labels=[pack(col) for col in y.T]
    elim=set()
    feasible=[]
    for a in labels:
        elim.update(m^a for m,_,_ in rows)
        feasible.append([i for i,(m,_,_) in enumerate(rows) if m==a])
    elim.discard(0)
    basis=trim(elim)
    return basis,feasible,len(elim),rows

def main(s):
    x,y,g=training(s,groups=True)
    source=json.loads((HERE/'minima.json').read_bytes())['scenarios']['withdrawal_support']['rows']
    ans={}
    for j in range(4):
        index=np.flatnonzero(g%4==j)
        a=x[index]
        b=y[index]
        f,feas,n,catalog=field(a,b)
        print(j,n,len(f),file=sys.stderr,flush=True)
        chosen=solve(f)
        proof=exact(chosen)
        rows=[int(index[k]) for k in chosen['chosen']]
        picked=sum(1<<k for k in chosen['chosen'])
        prior=sum(1<<k for k,v in enumerate(index) if v in source)
        sizes=[]
        examples=[]
        for col,available in enumerate(feas):
            tag=pack(b[:,col])
            assert available==[i for i,(m,_,_) in enumerate(catalog) if not (m^tag)&picked]
            accepts=[i for i,(m,_,_) in enumerate(catalog) if not (m^tag)&prior]
            assert available[0]==accepts[0]
            sizes.append([len(available),len(accepts)])
            extra=sorted(set(accepts)-set(available))
            if extra:
                i=extra[0]
                k=next(indices(catalog[i][0]^tag))
                examples.append([col,i,int(index[k])])
        ans[j]=dict(n=n,proof=proof,selected=chosen,rows=rows,sizes=sizes,examples=examples,
            sha=hashlib.sha256(json.dumps(feas,separators=(',',':')).encode()).hexdigest())
    return ans

if __name__=='__main__':
    print(json.dumps(main(Suite(sys.argv[1])),indent=1,sort_keys=True))
