"""Distribution-wide validity and a target-specific power certificate for fresh counts."""
from support import (np,g,N,WORLD_SEED,compiled,population,BASE,quotient,box,plan,
                     Sharper,direct_observe,physical_witness,contains,solve,meta,actor,
                     HERE,digest,json,sys,quantized,support,prove)
from ranges import F, UNIT, C, frequency_cells
from risk import affinity_lower,bounds
from itertools import product

assert digest(HERE/'close.json')=='0d4eadab7fb0d6bd7d1d75264ec60fd023fefd7a4f44e0cdad849e87d83b23c7'
assert digest(HERE/'risk.json')=='35609eee7ba223d9c2ff1f3c3c86e007cc91a541d5bee9e4fc59c7b41338bc0f'

DESIGN=((11,30,'root'),(12,32,'support'),(13,34,'full'))
PAD=2**-48


def grid(center,bits):
    # 'center' uses half-step units. Even codes give cells shifted by half a step.
    return (np.asarray(center,dtype='i8')[:,None]+np.array([[-1,1]]))/2**(bits+1)


def eligible(interval,bits):
    """Finite public decoder. Enumerate all product cells containing the interval."""
    if interval.shape!=(7,2) or not np.isfinite(interval).all():
        raise ValueError('unexpected input')
    l,h=interval.T
    if not ((l>0)&(l<h)&(h<1)).all():
        return
    scale=1<<(bits+1)
    # For this input contract the bounds are exact multiples of 2^-48.
    low=np.ceil(h*scale).astype('i8')-1
    high=np.floor(l*scale).astype('i8')+1
    choices=[range(int(a),int(b)+1) for a,b in zip(low,high,strict=True)]
    for center in product(*choices):
        cell=grid(center,bits)
        assert (cell[:,0]<=l).all() and (cell[:,1]>=h).all()
        yield center,cell


def cells_from_counts(counts,bits,exponent):
    if (bits,exponent) not in [(b,k) for b,k,_ in DESIGN]:
        raise ValueError('unsupported design')
    n=1<<exponent
    if len(counts)!=7 or not all(type(k) is int and 0<=k<=n for k in counts):
        raise ValueError('invalid counts')
    mid=np.array(counts,dtype='i8')/n
    radius=2/(1<<(exponent//2))+PAD
    yield from eligible(np.stack([mid-radius,mid+radius],1),bits)


def validate(lib,cell,worlds,scope):
    if scope not in ('root','support','full'):
        raise ValueError('invalid scope')
    theta=solve(cell.mean(1))
    assert physical_witness(theta) and contains(cell,direct_observe(theta))
    candidate=actor(theta)
    envelope=box(cell)
    assert .06<envelope[6,0]<=envelope[6,1]<.12
    checker=Sharper(lib,envelope,candidate)
    verified=0
    info=[]
    actions=[]
    for i,p in enumerate(worlds):
        tree=plan(p,candidate)
        if scope=='root':
            key=g.context.canonical(g.CTX.initial(p))
            tree={key:tree[key]}
        if scope=='support':
            tree=support(p,tree)
        ok=True
        for key,wanted in tree.items():
            state=json.loads(key)
            if checker.choose(p,state)!=wanted:
                detail=prove(checker,p,state,wanted,cell)
                info.append(dict(world=i,tick=state['tick'],choice=wanted,**detail))
                if not detail['proved']:
                    ok=False
                    break
        actions.append(tree if ok else None)
        if ok:
            verified|=1<<i
    return actions,dict(verified=verified.bit_count(),mask=hex(verified),refined=info)


def recover(lib,counts,design,worlds):
    """Return a tree only on universal agreement inside a cell. Errors reject."""
    if design not in DESIGN:
        raise ValueError('unsupported request')
    bits,exponent,scope=design
    result=[None]*len(worlds)
    for _,cell in cells_from_counts(counts,bits,exponent):
        try:
            actions,_=validate(lib,cell,worlds,scope)
        except (AssertionError,ValueError,RuntimeError,ArithmeticError):
            continue
        for i,tree in enumerate(actions):
            if result[i] is None:
                result[i]=tree
        if all(t is not None for t in result):
            break
    return result


def assurance(lib,truth,design,worlds):
    bits,exponent,scope=design
    scale=1<<(bits+1)
    center=tuple((v.mid()*scale+UNIT//2)//UNIT for v in truth)
    cell=grid(center,bits)
    radius=2/(1<<(exponent//2))+PAD
    # Show ONE grid cell is eligible for every sample whose confidence box covers truth.
    gap=min(min(v.lo-C(float(a)).hi,C(float(b)).lo-v.hi)
            for (a,b),v in zip(cell,truth,strict=True))
    assert gap>2*C(radius).hi
    actions,row=validate(lib,cell,worlds,scope)
    for p,t in zip(worlds,actions,strict=True):
        if t is None:
            continue
        original=plan(p,g.BASE)
        assert t.items()<=original.items()
        if scope=='support':
            assert t==support(p,original)
        if scope=='full':
            assert t==original
    print(scope,row['verified'],len(row['refined']),file=sys.stderr,flush=True)
    return dict(scope=scope,bits=bits,n=1<<exponent,
                centers_half_steps=center,min_gap_units_2m48=gap*(1<<48)//UNIT,
                twice_radius_units_2m48=int(2*radius*(1<<48)),**row)


def run():
    worlds=population(N)
    y=direct_observe(quotient(BASE['core']['raw']))
    with compiled() as lib:
        rows={d[-1]:assurance(lib,y,d,worlds) for d in DESIGN[::-1]}
    cell=quantized(y,11)
    v=cell.mean(1)+15/32*(cell[:,1]-cell[:,0])*np.array([1,1,-1,1,1,1,-1])
    t=solve(v)
    assert physical_witness(t)
    r=affinity_lower(y,direct_observe(t))
    return dict(**meta('COUNTS.md','counts.py','close.json','risk.json','risk.py',
                       'tight.cpp','tight.py','minimum.py','support.py','support.json'),
                seed=WORLD_SEED,worlds=N,results=rows,support_pair=bounds(r))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
