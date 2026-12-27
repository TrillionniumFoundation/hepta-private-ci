"""Minimal extra returned bits to preserve the already verified winning label set."""
from core import (np,g,F,json,meta,digest,HERE,S,TEST,TEST_SEED,worlds,build,schedule,plan,
                  edit,hash_trees,compiled,LAWS,physical_witness,direct_observe,coefficients,sys)
from resolution import event,rounded,solve,C,UNIT
from release import cells,CODES
from benchmark import outward

assert digest(HERE/'release.json')=='d2caacd86fdfbc8ef6985196eb3262f126bd279afbd18ad96f56272653b0f77c'
# Tuned on the limiting branch only. This order is not evidence of a sign.
RECIPE=[1,1,0,2,1,0,2,6,1,0,3,2,6,1,0,3,5,2,6,1,0,3,5,2,4,6]
SIGNS=[1,-1,1,-1,1,1,1]


def regions(mask):
    coarse=tuple(tuple(j//2 for j in s) for s in CODES)
    x=cells(9,coarse)
    y=cells(10,CODES)
    for i in range(7):
        if mask>>i&1:
            x[1,i]=y[1,i]
    assert np.all(x[:,:,0]<=y[:,:,0]) and np.all(x[:,:,1]>=y[:,:,1])
    return x


def opposed(lib,case,x):
    # The earlier near-corner grid missed one negative case.
    y=x.mean(1)+np.array(SIGNS)*(.5-2**-15)*(x[:,1]-x[:,0])
    t=solve(y)
    assert physical_witness(t)
    gap=min(min(v.lo-C(float(a)).hi,C(float(b)).lo-v.hi)
            for (a,b),v in zip(x,direct_observe(t),strict=True))
    assert gap>0
    lo,hi=event(lib,coefficients(np.stack([t,t],1)),case)
    assert hi<0
    return dict(physical=t.tolist(),distance_units_2m48=(gap<<48)//UNIT,upper=hi)


def bound(lib,case,x,recipe):
    stats=dict(nodes=0,leaves=0,depth=0,minimum=S)
    def visit(cell,d):
        a,b=event(lib,rounded(cell.tobytes()),case)
        stats['nodes']+=1
        if stats['nodes']%1000==0:
            print('partition',stats['nodes'],file=sys.stderr,flush=True)
        if a>0:
            stats['depth']=max(stats['depth'],d)
            stats['leaves']+=1
            stats['minimum']=min(stats['minimum'],a)
            return True
        if d==len(recipe) or stats['nodes']>=40000:
            return False
        k=recipe[d]
        l,h=cell[k]
        m=(l+h)/2
        assert m-l==h-m and l<m<h
        u=cell.copy()
        v=cell.copy()
        u[k,1]=v[k,0]=m
        return visit(u,d+1) and visit(v,d+1)
    stats['proved']=visit(x,0)
    return stats


def run():
    # Recreate the chosen edit and verify its exact archived action digest.
    winner,=json.loads((HERE/'complete.json').read_bytes())['winners']
    previous=json.loads((HERE/'release.json').read_bytes())['items']
    worlds512=worlds(TEST_SEED,TEST,1.)
    with compiled(True) as lib:
        rows,trees=build(lib,worlds512,{},{})
        direct,receipt=edit(np.array(winner['direct']['delta']))
        actual=[plan(p,direct) for p in worlds512]
        assert previous['direct']['readback']==receipt
        assert hash_trees(worlds512,actual)==previous['direct']['plans']==previous['gradient']['plans']
        ids=[j for j,r in enumerate(rows) if actual[r.world][r.key]!=r.original]
        assert ids==previous['direct']['rows']
        cases={j:(schedule(worlds512[rows[j].world]),json.loads(rows[j].key),-rows[j].sign)
               for j in ids}
        # Every refinement missing index 0 is a supercell of mask 126.
        # Every refinement using only index 0 is a supercell of mask 1.
        bad={m:opposed(lib,cases[738],regions(m)[1]) for m in (1,126)}
        plan_mask=5
        info={law:{} for law in LAWS}
        for i,law in enumerate(LAWS):
            x=regions(plan_mask)[i]
            for j,case in cases.items():
                recipe=RECIPE if i==1 and j==738 else [0,1,2]*5
                record=bound(lib,case,x,recipe)
                print(law,j,record,file=sys.stderr,flush=True)
                info[law][j]=record
    result=dict(signature_counts=[7*9,7*9+plan_mask.bit_count()],added_mask=plan_mask,
                unit=1/S,negative=bad,positive=info)
    if all(z['proved'] for block in info.values() for z in block.values()):
        # Arbitrary extra A bits do not restrict the independent B environment.
        assert all(any(mask&forbidden==mask for forbidden in bad)
                   for mask in range(1<<7) if mask.bit_count()<plan_mask.bit_count())
        lower=sum(2*rows[j].weight*min(info[law][j]['minimum'] for law in LAWS)/S
                  for j in ids)/TEST
        assert lower>0
        result.update(minimum_additional=plan_mask.bit_count(),
                      lower=outward(lower),exact=[lower.numerator,lower.denominator])
    return dict(**meta('INCREMENT.md','increment.py','release.json','release.py','benchmark.py',
                       'resolution.py','complete.json'),panel=TEST,seed=TEST_SEED,**result)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
