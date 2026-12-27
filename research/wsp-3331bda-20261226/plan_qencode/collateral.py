"""How many additional single-state protections conflict with the given target?"""
from complete import *
from copy import copy

GAP=GAMMAS[1]
M=GAP-NOISE


def extend(g,p,s,pred,old):
    # Append just the old-action comparisons for this off-tree decision. Its
    # own margin is zero, so subtract GAP before applying M to every row.
    h=vector(inputs(p,s,pred))
    x=vector(np.r_[CTX.public_features(p,s),pred['mass'],pred['bank']])
    require(max(map(abs,h))<=1 and max(map(abs,x))<=8,'features')
    scores=vector(pred['q'])
    for j in (1,2,3):
        q=dot(h,vector(BASE_WORDS[j-1]))
        require(abs(q-scores[j])<NOISE,'readout')
        scores[j]=q
    rows=[]
    offsets=[]
    for j,ok in enumerate(CTX.legal(p,s)):
        if ok and j!=old:
            signs=[int(old==t)-int(j==t) for t in (1,2,3)]
            if any(signs):
                rows.append([a*v if a else F(0) for vec in (h,x) for a in signs for v in vec])
                offsets.append(scores[j]-scores[old]-GAP)
    require(rows,'changed static comparator')
    z=copy(g)
    z.common=max(g.common,max(v.denominator for row in rows for v in row))
    z.scale=max(g.scale,z.common,max(v.denominator for v in offsets))
    z.matrix=([[a*(z.common//g.common) for a in row] for row in g.matrix] if z.common!=g.common
              else list(g.matrix))
    z.matrix.extend([[int(z.common*v) for v in row] for row in rows])
    z.offset=[a*(z.scale//g.scale) for a in g.offset]+[int(v*z.scale) for v in offsets]
    z.meta=g.meta+[None]*len(rows)
    z.base=range(len(z.meta))
    z.A=np.vstack([g.A,np.array(rows,dtype=float)])
    z.g=np.r_[g.g,np.array(offsets,dtype=float)]
    return z


def blocked(z,cols,y):
    if not y:
        return False
    cut=z.witness(y,M)
    v=sum(sum(q*z.matrix[h][j] for h,q in y)**2 for j in cols)
    return v<=cut.threshold


def propose(z,cols):
    live=np.any(z.A[:,cols]!=0,axis=1)
    for i,r in enumerate(z.rhs(M)):
        if not live[i] and r>0:
            return [[i,1]]
    try:
        query=z.numerical(cols,M,np.flatnonzero(live).tolist())
        y=[[i,round(v*(1<<38))] for i,v in query if v>2**-38]
        return y if blocked(z,cols,y) else None
    except (ValueError,RuntimeError,np.linalg.LinAlgError):
        return None


def inspect(p,route,row,risk,proofs=None):
    nodes=sc.first(p)
    g=Geometry(p,nodes,route)
    states,paths=graph(p)
    subset=row[str(GAP)]
    active=subset['active']
    d,note=fit(g,active,GAP)
    actor,info=load(d)
    require(info['archive']==subset['results']['direct']['record']['archive'],'fixed candidate')
    tree={sc.context.canonical(s) for s in na.check(p,sc.target(nodes,route))[0].values()}
    full=columns(UNION)
    smaller=[full[j] for j in active]
    rows=[]
    counts=Counter()
    for k in sorted(states):
        if k in tree:
            continue
        s=states[k]
        pred=BASE.predict(p,s)
        old=sc.action(p,s,pred)
        new=sc.action(p,s,actor.predict(p,s))
        if old==new:
            continue
        z=extend(g,p,s,pred,old)
        prev=None if proofs is None else proofs[len(rows)]
        r=dict(key=sha(k.encode()),path=paths[k],original=old,observed=new)
        for key,coords in [('full',full),('subset',smaller)]:
            if key=='subset' and r['full']:
                y=r['full']
                r[key]='same'
            else:
                y=propose(z,coords) if prev is None else prev[key]
                r[key]=y
            if y:
                require(blocked(z,coords,y),'insufficient dual bound')
                counts[key]+=1
        rows.append(r)
    require(len(rows)==risk['results']['direct_1/32768']['off_tree_changes'],'changed states')
    return dict(rows=rows,proven=dict(counts),observed=len(rows))


def study(proofs=None):
    worlds,plans=routes()
    sparse=json.loads((HERE/'cardinal.json').read_bytes())['rows']
    risk=json.loads((HERE/'complete.json').read_bytes())['risk']
    rows={}
    for i in TARGET:
        k=str(i)
        rows[k]=inspect(worlds[i],plans[i],sparse[k],risk[k],None if proofs is None else proofs[k]['rows'])
        print(k,rows[k]['observed'],rows[k]['proven'],flush=True)
    return dict(worlds=rows,sources={k:sha((HERE/k).read_bytes()) for k in
           ('complete.json','collateral.py','COLLATERAL.md')})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--verify',action='store_true')
    args=ap.parse_args()
    dest=HERE/'collateral.json'
    prior=json.loads(dest.read_bytes())['worlds'] if args.verify else None
    content=pack(study(prior))+b'\n'
    if args.check or args.verify:
        require(content==dest.read_bytes(),'proof mismatch')
    else:
        with dest.open('xb') as f:
            f.write(content)
    print(len(content),sha(content))
