"""Separate provably unsafe coarse observations from unfinished interval proofs."""
from core import (np,F,g,S,TEST,TEST_SEED,FIT,FIT_SEED,LAWS,targets,build,worlds,
                  json,HERE,digest,sys,generation,compiled,direct_observe,quotient,
                  coefficients,physical_witness,box,BASE,quantized,directed,
                  schedule,measurements,meta,KEY,sha256)
from ranges import C,UNIT
from study import solve
from inverse import renewal
from scipy.linalg import expm
from itertools import product
from functools import lru_cache

assert digest(HERE/'holdout.json')=='aabb1f19dad2ff9c84244c0a9fa52c6a6df5e05757bc831f817ebb4e991210a9'
BITS=tuple(range(7,13))


@lru_cache(maxsize=4096)
def rounded(tag):
    b=box(np.frombuffer(tag,dtype=float).reshape(7,2))
    assert .06<b[6,0]<=b[6,1]<.12
    return coefficients(b)


def event(lib,coef,case):
    times,s,sign=case
    bounds=directed(lib,coef,times,s)
    lo,hi=map(int,bounds[0])
    return (lo,hi) if sign==1 else (-hi,-lo)


def split(lib,cell,case,depth):
    a,b=event(lib,rounded(cell.tobytes()),case)
    if a>0:
        return a,1,depth
    if depth==6:
        return None
    k=depth%3
    l,h=cell[k]
    m=(l+h)/2
    assert m-l==h-m and l<m<h
    left=cell.copy()
    right=cell.copy()
    left[k,1]=right[k,0]=m
    x=split(lib,left,case,depth+1)
    if x is None:
        return None
    y=split(lib,right,case,depth+1)
    if y is None:
        return None
    return min(x[0],y[0]),x[1]+y[1],max(x[2],y[2])


def floating(x,cases):
    kernels={}
    for idx,(ts,state,sign) in cases.items():
        r=np.zeros(33)
        r[15-ts[7]]=r[15+ts[7]]=.5
        emit=measurements(state,BASE['confusion'])[:,:,0]/S
        pos=(np.array(BASE['coordinates'])>0).astype(int)
        for i,j in enumerate(ts[:6]):
            if j not in kernels:
                kernels[j]=expm(renewal(x,j%3-1)*(.25,.5,.75,1.5)[j//3])
            r=(r@kernels[j])*emit[i,pos]
        if sign*(r@(2*pos-1))<0:
            yield idx


def witness(lib,cell,cases):
    remaining=dict(cases)
    result={}
    for code,signs in enumerate([(0,)*7,*product((1,-1),repeat=7)]):
        if not remaining:
            break
        y=cell.mean(1)+np.array(signs)*(.5-2**-10)*(cell[:,1]-cell[:,0])
        try:
            t=solve(y)
        except (ArithmeticError,RuntimeError,ValueError):
            continue
        if not physical_witness(t):
            continue
        suggested=list(floating(t,remaining))
        if not suggested:
            continue
        distance=min(min(v.lo-C(float(a)).hi,C(float(b)).lo-v.hi)
                     for (a,b),v in zip(cell,direct_observe(t),strict=True))
        if distance<=0:
            continue
        coef=coefficients(np.stack([t,t],1))
        for i in suggested:
            lo,hi=event(lib,coef,remaining[i])
            if hi<0:
                result[i]=dict(status='opposed',code=code,upper=hi,
                               gap_units_2m48=(distance<<48)//UNIT)
                del remaining[i]
    return result


def run():
    forms=(('normal',FIT_SEED,FIT,1.),('half',FIT_SEED,FIT,.5),('seen',TEST_SEED,TEST,1.))
    cases={}
    descriptions={}
    regimes={}
    with compiled() as lib:
        bank=generation((99,))
        for name,seed,n,level in forms:
            panel=worlds(seed,n,level)
            rows,clean=build(lib,panel,bank,{})
            for j in targets(rows,99):
                r=rows[j]
                label=name+'_'+str(j)
                cases[label]=(schedule(panel[r.world]),json.loads(r.key),-r.sign)
                descriptions[label]=dict(panel=name,world=r.world,row=j,old=r.original,
                    digest=sha256(r.key.encode()).hexdigest(),exact=list(r.margins(99)))
        signals=(BASE['core']['raw'],g.codec.decode(g.E6)['nominal_raw'])
        for bit in BITS:
            out={}
            for law,raw in zip(LAWS,signals,strict=True):
                cell=quantized(direct_observe(quotient(raw)),bit)
                stats={}
                for name,case in cases.items():
                    lo,hi=event(lib,rounded(cell.tobytes()),case)
                    assert hi>0
                    if lo>0:
                        stats[name]=dict(status='proved',lower=lo,depth=0,leaves=1)
                pending={name:case for name,case in cases.items() if name not in stats}
                stats.update(witness(lib,cell,pending))
                for name,case in pending.items():
                    if name in stats:
                        continue
                    verdict=split(lib,cell,case,0)
                    if verdict is None:
                        stats[name]=dict(status='unknown')
                    else:
                        m,count,d=verdict
                        stats[name]=dict(status='proved',lower=m,leaves=count,depth=d)
                out[law]=stats
                print(bit,law,len(pending),sum(v['status']=='unknown' for v in stats.values()),
                      file=sys.stderr,flush=True)
            regimes[bit]=out
    summaries={}
    for label in cases:
        yes=[]
        no=[]
        for bit,out in regimes.items():
            results=[r[label]['status'] for r in out.values()]
            if set(results)=={'proved'}:
                yes.append(bit)
            if 'opposed' in results:
                no.append(bit)
        assert not no or not yes or max(no)<min(yes)
        summaries[label]=dict(sufficient=min(yes) if yes else None,necessary=1+max(no) if no else None)
    return dict(**meta('RESOLUTION.md','resolution.py','holdout.json'),
                unit=1/S,votes=descriptions,detailed=regimes,summary=summaries)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
