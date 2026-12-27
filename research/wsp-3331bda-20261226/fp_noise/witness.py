"""Admissible in-cell alternatives and singleton trajectory certificates."""
from study import (np,g,HERE,BASE,N,compiled,Bound,population,plan,hash_plans,actor,
                   certify,action,meta,quotient,json,sha256,cells,solve,direct_observe,
                   contains,physical_witness)
from ranges import LEVELS, digest, WORLD_SEED
import sys


DIRECTIONS=[(-1,1,1,0,-1,-1,-1),(1,1,-1,1,1,-1,1),(1,-1,1,-1,-1,1,1)]


def alternatives(cell):
    center=cell.mean(1)
    yield 0,center
    for k,d in enumerate(DIRECTIONS,1):
        step=(15/32)*(cell[:,1]-cell[:,0])*np.array(d)
        yield k,center+step
        yield -k,center-step


def branch(p,s,parent,other):
    observed=action(p,s,other)
    a=parent[g.context.canonical(s)]
    if observed!=a:
        return [(s,observed)]
    if a not in g.TERMINAL:
        for child in g.children(p,s,a):
            sub=branch(p,child,parent,other)
            if sub:
                return [(s,observed)]+sub
    return []


def search(lib,cell,worlds,trees,eligible):
    bits=roots=0
    tried=[]
    proof=sha256()
    checks=0
    for direction,y in alternatives(cell):
        try:
            a=solve(y)
        except (ValueError,RuntimeError):
            continue
        if not physical_witness(a) or not contains(cell,direct_observe(a)):
            continue
        policy=actor(a)
        witness=None
        new_count=new_roots=0
        for i in eligible:
            if (roots>>i)&1:
                continue
            p=worlds[i]
            path=branch(p,g.CTX.initial(p),trees[i],policy)
            if not path:
                continue
            if (bits>>i)&1 and len(path)>1:
                continue
            if witness is None:
                witness=Bound(lib,np.column_stack([a,a]),policy,g.CTX)
            if any(witness.choose(p,s)!=k for s,k in path):
                continue
            if not (bits>>i)&1:
                new_count+=1
            bits|=1<<i
            if len(path)==1:
                roots|=1<<i
                new_roots+=1
            proof.update(g.codec.canonical([i,direction,a.tolist(),path]))
        if witness:
            checks+=witness.checks
        tried.append([direction,new_count,new_roots])
    return dict(full=bits.bit_count(),root=roots.bit_count(),full_bits=hex(bits),
                root_bits=hex(roots),checked=checks,found_by=tried,proof=proof.hexdigest())


def run():
    result=json.loads((HERE/'study.json').read_bytes())
    assert not result['smoke'] and result['world_seed']==WORLD_SEED and result['worlds']==N
    assert all(digest(HERE/k)==v for k,v in result['source'].items())
    worlds=population(N)
    trees=[plan(p,g.BASE) for p in worlds]
    truth=quotient(BASE['core']['raw'])
    target=direct_observe(truth)
    all_worlds=(1<<N)-1
    reports={}
    with compiled() as lib:
        baseline=Bound(lib,np.column_stack([truth,truth]),g.BASE,g.CTX)
        for p,tree in zip(worlds,trees,strict=True):
            assert certify(baseline,p,tree)==(1,1)
        for name,c,_ in cells(target):
            record=result['cells'][name]
            assert contains(c,target)
            accepted=int(record['accepted_bits'],16)
            confirmed=int(record['root_bits'],16)
            rows=[i for i in range(N) if not (accepted>>i)&1]
            if not rows:
                continue
            r=search(lib,c,worlds,trees,rows)
            assert not (int(r['full_bits'],16)&accepted)
            assert not (int(r['root_bits'],16)&confirmed)
            r['unknown']=N-record['full_accept']-r['full']
            r['unknown_root']=N-record['root_accept']-r['root']
            reports[name]=r
            print(name,r['full'],r['root'],r['unknown'],file=sys.stderr,flush=True)
    # Narrower boxes are nested. A verified disagreement there is also a witness in all parents.
    union=0
    for depth in reversed(LEVELS):
        name='b'+str(depth)
        if name in reports:
            union|=int(reports[name]['full_bits'],16)
            reports[name]['propagated_full']=union.bit_count()
        assert union&int(result['cells'][name]['accepted_bits'],16)==0
        assert union<=all_worlds
    return dict(**meta('witness.py','WITNESS.md','study.json'),worlds=N,
                baseline=hash_plans(worlds,trees),results=reports)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
