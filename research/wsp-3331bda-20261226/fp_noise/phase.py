"""One additional family of product cells for unresolved full-tree requests."""
from narrow import (np,g,N,WORLD_SEED,compiled,population,BASE,quotient,plan,
                    direct_observe,meta,HERE,digest,json,sys,product,PAD,UNIT,C,
                    verify,decode)
assert digest(HERE/'narrow.json')=='15ed1b67d9afc92663e0a54a85c8677834d7186a406c026a23f80ba3e0b83da7'
SHIFT=np.array([1,1,0,0,0,0,0],dtype='i8')
RES=1<<15
TRIALS=1<<32


def encode(code):
    return ((2*np.asarray(code,dtype='i8')+SHIFT)[:,None]+np.array([[-3,3]]))/RES


def extra(counts):
    if len(counts)!=7 or not all(type(k) is int and 0<=k<=TRIALS for k in counts):
        raise ValueError('unexpected count')
    x=np.array(counts,dtype='i8')/TRIALS
    l=x-(1/RES+PAD)
    h=x+(1/RES+PAD)
    if l.min()<=0 or h.max()>=1:
        return
    lo=np.ceil((RES*h-3-SHIFT)/2).astype('i8')
    hi=np.floor((RES*l+3-SHIFT)/2).astype('i8')
    assert (hi-lo<2).all()
    for codes in product(*(range(int(a),int(b)+1) for a,b in zip(lo,hi,strict=True))):
        cell=encode(codes)
        assert (cell[:,0]<=l).all() and (cell[:,1]>=h).all()
        yield codes,cell


def complete(lib,counts,worlds):
    """Add one phase to the public count-only decoder."""
    answer=decode(lib,counts,(32,'full'),worlds)
    for _,cell in extra(counts):
        todo=[i for i,t in enumerate(answer) if t is None]
        if not todo:
            break
        try:
            plans,_=verify(lib,cell,[worlds[i] for i in todo],'full')
        except (AssertionError,ValueError,RuntimeError,ArithmeticError):
            continue
        for i,t in zip(todo,plans,strict=True):
            answer[i]=t
    return answer


def run():
    history=json.loads((HERE/'narrow.json').read_bytes())['results']['full']
    mask=int(history['mask'],16)
    todo=[i for i in range(N) if not (mask>>i)&1]
    worlds=population(N)
    y=direct_observe(quotient(BASE['core']['raw']))
    code=tuple((v.mid()*RES+(1-int(d))*UNIT)//(2*UNIT) for v,d in zip(y,SHIFT,strict=True))
    cell=encode(code)
    gap=min(min(v.lo-C(float(a)).hi,C(float(b)).lo-v.hi)
            for (a,b),v in zip(cell,y,strict=True))
    radius=1/RES+PAD
    assert gap>2*C(radius).hi
    with compiled() as lib:
        plans,row=verify(lib,cell,[worlds[i] for i in todo],'full')
    for i,t in zip(todo,plans,strict=True):
        if t is not None:
            assert t==plan(worlds[i],g.BASE)
            mask|=1<<i
    return dict(**meta('PHASE.md','phase.py','narrow.py','narrow.json','counts.py',
                       'close.py','tight.cpp','tight.py','minimum.py','support.py'),
                worlds=N,seed=WORLD_SEED,n=TRIALS,centers=code,shift=SHIFT.tolist(),
                previous=history['verified'],subset_ids=todo,subset_report=row,
                min_gap_units_2m48=gap*(1<<48)//UNIT,
                twice_radius_units_2m48=int(2*radius*(1<<48)),verified=mask.bit_count(),
                mask=hex(mask))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
