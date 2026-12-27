"""Verify feasibility and exclusions without LP, SLSQP or a training invocation."""
from core import (np,F,g,S,WIDTH,FIT,FIT_SEED,TEST,TEST_SEED,LAWS,targets,build,worlds,
                  plan,KEY,json,HERE,digest,sys,generation,flip,edit,hash_trees,BALLOT)
from subsets import load,expose_all


def read(label):
    r=json.loads((HERE/(label+'.json')).read_bytes())
    for k,v in r['source'].items():
        assert digest(HERE/k)==v
    return r


def audit(rows,facts,selected):
    mapping=[]
    labels=set(selected)
    for j,(row,item) in enumerate(zip(rows,facts,strict=True)):
        if item is None:
            assert row.original in (1,2,3)
            continue
        if row.original in (1,2,3):
            mapping.extend([(j,1),(j,-1)])
        else:
            mapping.append((j,-row.sign if j in labels else row.sign))
    return mapping


def contrary(kind,record,rows,facts,choices,selected):
    mapping=audit(rows,facts,selected)
    lower=[0]*49
    upper=[0]*49
    rhs=0
    fixed=0
    for index,amount in record['multipliers']:
        assert 0<=index<len(mapping) and type(amount) is int and amount>0
        j,sign=mapping[index]
        h,(l,u),(zlo,zhi)=facts[j]
        if j in choices:
            fixed|=1<<choices.index(j)
        step=l if rows[j].original>3 else -u
        rhs+=amount*(step-zhi if sign>0 else step+zlo)
        for k,(left,right) in enumerate(h):
            lower[k]+=amount*(int(left) if sign>0 else -int(right))
            upper[k]+=amount*(int(right) if sign>0 else -int(left))
    sizes=[max(abs(a),abs(b)) for a,b in zip(lower,upper,strict=True)]
    assert record['rhs']==rhs and rhs>0
    difference=(56*rhs-5*sum(sizes) if kind=='box'
                else 64*rhs*rhs-25*sum(v*v for v in sizes))
    assert difference==record['gap'] and difference>0
    return fixed


def witness(kind,record,panel,rows,facts,trees,selected):
    candidate,receipt=edit(np.asarray(record['delta']))
    assert record['archive']==receipt['archive']
    control=flip(trees,rows,selected)
    assert hash_trees(panel,control)==record['plans']
    assert control==[plan(p,candidate) for p in panel]
    def weights(actor):
        return [F(w) for w in [*actor.network['w2'][3],actor.network['b2'][3]]]
    w=weights(candidate)
    delta=[value-base for value,base in zip(w,weights(g.BASE),strict=True)]
    assert sum(v*v for v in delta)<=BALLOT**2
    if kind=='box':
        assert max(map(abs,delta))<=F(5,56)
    # Independent absolute-logit check. No use of the proposed margin or delta bounds.
    unit=max(p.denominator for p in w)
    integers=[int(unit*p) for p in w]
    assert all(F(v,unit)==p for v,p in zip(integers,w,strict=True))
    mask=set(selected)
    for j,(r,item) in enumerate(zip(rows,facts,strict=True)):
        if item is None:
            assert j not in mask and r.original in (1,2,3)
            continue
        h,(l,u),_=item
        low=sum(m*int(pair[m<0]) for m,pair in zip(integers,h.tolist(),strict=True))
        high=sum(m*int(pair[m>=0]) for m,pair in zip(integers,h.tolist(),strict=True))
        if r.original in (1,2,3):
            assert max(-low,high)<l*unit
        else:
            sign=-r.sign if j in mask else r.sign
            assert (low if sign>0 else -high)>u*unit


def parse_ids(mask,choices):
    assert 0<=mask<(1<<len(choices))
    return [j for i,j in enumerate(choices) if (mask>>i)&1]


def verify():
    base=read('subsets')
    front=read('frontier')
    n_yes=n_no=n_total=0
    with load() as lib:
        bank=generation((WIDTH,))
        for seed,n,level in ((FIT_SEED,FIT,1.),(FIT_SEED,FIT,.5),(TEST_SEED,TEST,1.)):
            panel=worlds(seed,n,level)
            rows,trees=build(lib,panel,bank,{})
            facts=expose_all(lib,panel,rows)
            choices=targets(rows)
            target=front if n==TEST else base['results'][str(level)]
            assert choices==target['targets']
            for kind in ('box','ball'):
                if n==TEST:
                    section=target['searches'][kind]
                    history=section['history']
                else:
                    history=[dict(mask=int(k),**v[kind]) for k,v in target['results'].items()]
                todo=set(range(1<<len(choices)))
                positive=[]
                for entry in history:
                    mask=entry['mask']
                    assert mask in todo
                    selected=parse_ids(mask,choices)
                    assert bool(entry['proved'])!=bool(entry['excluded'])
                    if entry['proved']:
                        witness(kind,entry,panel,rows,facts,trees,selected)
                        hit={j for j in todo if j&mask==j}
                        positive.append(mask)
                        n_yes+=1
                    else:
                        fixed=contrary(kind,entry,rows,facts,choices,selected)
                        hit={j for j in todo if j&fixed==mask&fixed}
                        if n==TEST:
                            assert fixed==entry['active']
                        n_no+=1
                    if n==TEST:
                        assert len(hit)==entry['count']
                    else:
                        hit={mask}
                    n_total+=len(hit)
                    todo-=hit
                assert not todo
                if n==TEST:
                    assert sorted(positive)==sorted(section['front'])
                    for m in positive:
                        assert not any(n!=m and (m&n)==m for n in positive)
            print('verified',n,level,file=sys.stderr,flush=True)
    return dict(witnesses=n_yes,exclusions=n_no,assignments=n_total)


if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True))
