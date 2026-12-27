"""Exact support branching at the shared four-link architecture."""
from storage import *
import argparse

PAD=F(1,2**21)


def weights(g,y):
    return [sum(q*g.matrix[h][j] for h,q in y)**2 for j in columns(UNION)]


def survivors(g,y,k,m):
    # For any partial support the largest remaining squared scores supply
    # the maximal possible sum over completions. Prune in integer arithmetic.
    c=g.witness(y,m)
    sq=weights(g,y)
    rank=sorted(range(len(sq)),key=sq.__getitem__,reverse=True)
    vals=[sq[j] for j in rank]
    cum=[0]
    for v in vals:
        cum.append(cum[-1]+v)
    def visit(pos,left,need,chosen):
        if not left:
            if need<0:
                yield sorted(chosen)
            return
        for j in range(pos,len(vals)-left+1):
            if cum[j+left]-cum[j]<=need:
                break
            yield from visit(j+1,left-1,need-vals[j],chosen+[rank[j]])
    return visit(0,k,c.threshold,[])


def extra_cut(g,active,m):
    sub=[columns(UNION)[j] for j in active]
    block=g.A[:,sub]
    nonzero=np.any(block!=0,axis=1)
    for i,(z,t) in enumerate(zip(nonzero,g.rhs(m))):
        if not z and t>0:
            return [(i,1)]
    y=g.numerical(sub,m,np.flatnonzero(nonzero).tolist())
    return [(i,round(x*(1<<42))) for i,x in y if x>2**-42]


def screens(g,y,m):
    return weights(g,y),g.witness(y,m).threshold


def fit(g,active,gamma,mode='direct'):
    require(active==sorted(set(active)) and all(type(j) is int and 0<=j<151 for j in active),'support')
    sub=[columns(UNION)[j] for j in active]
    A=g.A[:,sub]
    size=np.linalg.norm(A,axis=1)
    live=size>0
    b=g.g+float(gamma+PAD)
    if np.any((~live)&(b>0)):
        return None,{}
    q,note=na.solve(A[live]/size[live,None],b[live]/size[live],mode)
    if (not np.isfinite(q).all() or np.linalg.norm(q)>float(CAP)-float(NOISE) or
            np.min(A@q-g.g)<float(gamma+NOISE)):
        return None,note
    d=np.zeros(151)
    d[active]=q
    return d,note


def find(g,y,k,gamma):
    cuts=[]
    allcuts=[]
    tried=0
    m=gamma-NOISE
    for active in survivors(g,y,k,m):
        tried+=1
        if any(sum(sq[j] for j in active)<=threshold for sq,threshold in cuts):
            continue
        d,_=fit(g,active,gamma)
        if d is not None:
            return active,tried,allcuts
        new=extra_cut(g,active,m)
        sq,b=screens(g,new,m)
        require(sum(sq[j] for j in active)<=b,'unclosed branch '+str(active))
        cuts.append((sq,b))
        allcuts.append(new)
        require(len(cuts)<=500,'certificate storage limit')
    return None,tried,allcuts


def verify(g,proof,gamma):
    k=proof['minimum']
    require(type(k) is int and 1<=k<=151 and str(gamma)==proof['gamma'],'proof scope')
    m=gamma-NOISE
    master=proof['primary']
    cuts=[screens(g,y,m) for y in proof['supplemental']]
    n=0
    for active in survivors(g,master,k-1,m):
        require(any(sum(sq[j] for j in active)<=limit for sq,limit in cuts),'support not excluded')
        n+=1
    require(n==proof['surviving_sets'],'count')


def actual(i,p,route,gamma):
    g=Geometry(p,sc.first(p),route)
    prior=json.loads((HERE/'support.json').read_bytes())['rows'][str(i)]['union']
    y=prior['dual']
    k=prior['lower']
    while k<=prior['upper']:
        active,tried,cuts=find(g,y,k,gamma)
        print(i,str(gamma),k,tried,len(cuts),active,flush=True)
        if active is not None:
            break
        k+=1
    require(active is not None,'no incumbent')
    none,n,extra=find(g,y,k-1,gamma)
    require(none is None,'found smaller support')
    proof=dict(minimum=k,primary=y,supplemental=extra,surviving_sets=n,gamma=str(gamma))
    verify(g,proof,gamma)
    results={}
    for mode in ('direct','bp'):
        q,info=fit(g,active,gamma,mode)
        require(q is not None,'missing upper witness')
        rec=evaluate(p,sc.first(p),route,g,UNION,q)
        require(rec['words']==k and rec['pass_within_schema'] and F(rec['min_gap'])>=gamma,'incumbent')
        results[mode]=dict(record=rec,solver=info)
    return dict(proof=proof,active=active,results=results,tried_on_incumbent_size=tried)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    options=ap.parse_args()
    worlds,paths=routes()
    rows={str(i):{str(gamma):actual(i,worlds[i],paths[i],gamma) for gamma in GAMMAS[1:]} for i in TARGET}
    result=dict(rows=rows,pad=str(PAD),sources={k:sha((HERE/k).read_bytes()) for k in
       ('storage.py','geometry.py','minimal.py','cases.py','support.json','cardinal.py')})
    raw=pack(result)+b'\n'
    dest=HERE/'cardinal.json'
    if options.check:
        require(dest.read_bytes()==raw,'replay')
    else:
        with dest.open('xb') as f:
            f.write(raw)
    print(len(raw),sha(raw))
