"""Targeted subdivision of the last undecided historical nodes."""
from tight import (np, json, HERE, digest, WORLD_SEED, N, meta, compiled, population, BASE,
                   actor,solve,box,plan,Sharper,coefficients,winner,g, S,
                   cells,quotient,quantized,direct_observe,physical_witness,contains)
from functools import lru_cache
import sys

assert digest(HERE/'tight.json')=='d51251c6326ccc9174bf7a5e85206084961ead100179c8c27f814a6abda8e4e2'
LEVELS=('b13','n32','b11')


@lru_cache(maxsize=4096)
def cached(cell):
    return coefficients(box(np.frombuffer(cell,dtype=np.float64).reshape(7,2)))


def prove(proof,p,s,chosen,initial):
    prior=proof.coef
    summary=dict(count=0,leaves=0,deepest=0,certified_margin=None)
    legal=g.CTX.legal(p,s)
    def visit(cell,depth):
        proof.coef=cached(cell.tobytes())
        value=proof.improve(p,s,True)
        summary['count']+=1
        summary['deepest']=max(depth,summary['deepest'])
        if winner(value,legal)==chosen:
            summary['leaves']+=1
            margin=int(value[chosen,0])-max(int(value[k,1]) for k in np.flatnonzero(legal) if k!=chosen)
            summary['certified_margin']=min(summary['certified_margin'] or 1.,margin/S)
            return True
        if depth>=9:
            return False
        dim=depth%3
        l,r=cell[dim]
        m=(l+r)/2
        assert l<m<r and m-l==r-m
        left=cell.copy()
        right=cell.copy()
        left[dim,1]=right[dim,0]=m
        return visit(left,depth+1) and visit(right,depth+1)
    try:
        summary['proved']=visit(initial,0)
    finally:
        proof.coef=prior
    return summary


def run():
    history=json.loads((HERE/'tight.json').read_bytes())
    cases=population(N)
    y=direct_observe(quotient(BASE['core']['raw']))
    cellmap={name:cell for name,cell,_ in cells(y)}
    witnesses=json.loads((HERE/'witness.json').read_bytes())['results']
    assert witnesses['b10']['root']>0 and witnesses['b12']['full']>0
    result={}
    with compiled() as lib:
        for label in LEVELS:
            cell=cellmap[label] if label.startswith('n') else quantized(y,int(label[1:]))
            x=solve(cell.mean(1))
            assert contains(cell,direct_observe(x)) and physical_witness(x)
            a=actor(x)
            checker=Sharper(lib,box(cell),a)
            root_only=label=='b11'
            scope='root' if root_only else 'full'
            prior=int(history['results'][label][scope+'_bits'],16)
            covered=prior
            reports=[]
            for i,p in enumerate(cases):
                if (prior>>i)&1:
                    continue
                ok=True
                tree=plan(p,a)
                for key,selected in tree.items():
                    s=json.loads(key)
                    if root_only and s['tick']!=0:
                        continue
                    if checker.choose(p,s)!=selected:
                        item=prove(checker,p,s,selected,cell)
                        reports.append(dict(world=i,tick=s['tick'],choice=selected,**item))
                        print(label,i,item,file=sys.stderr,flush=True)
                        if not item['proved']:
                            ok=False
                            break
                if ok:
                    covered|=1<<i
            result[label]=dict(scope=scope,previous=prior.bit_count(),covered=covered.bit_count(),
                               bits=hex(covered),refinements=reports)
    return dict(**meta('tight.cpp','tight.py','tight.json','study.json','witness.json',
                       'MINIMUM.md','minimum.py'),worlds=N,seed=WORLD_SEED,results=result)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
