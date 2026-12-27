"""A tighter public lattice covers fresh samples without any target-specific offset."""
from counts import (np,g,N,WORLD_SEED,compiled,population,BASE,quotient,box,plan,Sharper,
                    direct_observe,physical_witness,contains,solve,meta,actor,HERE,digest,
                    json,sys,support,validate,product,PAD,UNIT,C)
from close import partition
assert digest(HERE/'counts.json')=='aea5e1411891a7cdc425b04fb8a62970c517fcb8ba73b23ce1b49b9d2c711ff1'
QUERIES=((30,'root'),(32,'support'),(32,'full'))


def encode(codes,exponent):
    res=1<<(exponent//2-1)
    return (2*np.asarray(codes,dtype='i8')[:,None]+np.array([[-3,3]]))/res


def candidates(counts,exponent):
    if exponent not in (30,32):
        raise ValueError('unsupported sample size')
    n=1<<exponent
    if len(counts)!=7 or not all(type(k) is int and 0<=k<=n for k in counts):
        raise ValueError('invalid counts')
    res=1<<(exponent//2-1)
    mid=np.array(counts,dtype='i8')/n
    l=mid-(1/res+PAD)
    h=mid+(1/res+PAD)
    if l.min()<=0 or h.max()>=1:
        return
    # A candidate center is 2*code/res, with envelope +-3/res.
    lo=np.ceil((res*h-3)/2).astype('i8')
    hi=np.floor((res*l+3)/2).astype('i8')
    assert ((hi-lo+1)<=2).all()
    choices=[sorted(range(int(a),int(b)+1),key=lambda v:abs(2*v/res-x))
             for a,b,x in zip(lo,hi,mid,strict=True)]
    for code in product(*choices):
        cell=encode(code,exponent)
        assert (cell[:,0]<=l).all() and (cell[:,1]>=h).all()
        yield code,cell


def verify(lib,cell,worlds,scope):
    actions,report=validate(lib,cell,worlds,scope)
    mask=int(report['mask'],16)
    details=[]
    if mask!=(1<<len(worlds))-1:
        theta=solve(cell.mean(1))
        candidate=actor(theta)
        checker=Sharper(lib,box(cell),candidate)
        for i,p in enumerate(worlds):
            if actions[i] is not None:
                continue
            tree=plan(p,candidate)
            if scope=='root':
                key=g.context.canonical(g.CTX.initial(p))
                tree={key:tree[key]}
            if scope=='support':
                tree=support(p,tree)
            ok=True
            for key,chosen in tree.items():
                state=json.loads(key)
                if checker.choose(p,state)==chosen:
                    continue
                result=partition(checker,p,state,chosen,cell)
                details.append(dict(world=i,choice=chosen,tick=state['tick'],**result))
                print(scope,i,result,file=sys.stderr,flush=True)
                if not result['proved']:
                    ok=False
                    break
            if ok:
                actions[i]=tree
                mask|=1<<i
    return actions,dict(first=report,deep=details,verified=mask.bit_count(),mask=hex(mask))


def decode(lib,counts,query,worlds):
    """Only counts and public task inputs at inference. Missing proof rejects that world."""
    if query not in QUERIES:
        raise ValueError('invalid query')
    exponent,scope=query
    answer=[None]*len(worlds)
    for _,cell in candidates(counts,exponent):
        try:
            actions,_=verify(lib,cell,worlds,scope)
        except (AssertionError,ValueError,RuntimeError,ArithmeticError):
            continue
        for i,tree in enumerate(actions):
            if answer[i] is None:
                answer[i]=tree
        if all(t is not None for t in answer):
            break
    return answer


def assurance(lib,y,worlds,exponent,scope):
    res=1<<(exponent//2-1)
    code=tuple((v.mid()*res+UNIT)//(2*UNIT) for v in y)
    cell=encode(code,exponent)
    gap=min(min(v.lo-C(float(a)).hi,C(float(b)).lo-v.hi)
            for (a,b),v in zip(cell,y,strict=True))
    radius=1/res+PAD
    assert gap>2*C(radius).hi
    actions,row=verify(lib,cell,worlds,scope)
    for p,tree in zip(worlds,actions,strict=True):
        if tree is None:
            continue
        parent=plan(p,g.BASE)
        assert tree.items()<=parent.items()
        if scope=='full':
            assert tree==parent
        if scope=='support':
            assert tree==support(p,parent)
    print(scope,row['verified'],file=sys.stderr,flush=True)
    return dict(scope=scope,n=1<<exponent,center_codes=code,
                min_gap_units_2m48=gap*(1<<48)//UNIT,
                twice_radius_units_2m48=int(2*radius*(1<<48)),**row)


def run():
    worlds=population(N)
    y=direct_observe(quotient(BASE['core']['raw']))
    with compiled() as lib:
        r={s:assurance(lib,y,worlds,e,s) for e,s in QUERIES}
    return dict(**meta('NARROW.md','narrow.py','counts.py','counts.json','close.py',
                       'tight.cpp','tight.py','minimum.py','support.py'),
                worlds=N,seed=WORLD_SEED,results=r)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
