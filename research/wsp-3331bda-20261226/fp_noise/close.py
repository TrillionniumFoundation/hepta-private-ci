"""Resolve the two exceptions in the first positive-support proof."""
from support import (np,g,N,WORLD_SEED,compiled,population,BASE,quotient,box,plan,Sharper,
                     direct_observe,physical_witness,contains,solve,meta,actor,HERE,digest,
                     json,sys,quantized,support,sha256)
from minimum import cached,winner,S

assert digest(HERE/'support.json')=='6616997cd9da4ba8cf3117bceb4b3aee1953a6ce6c96f8c9c9837b66cf83d8ed'
SPLITS=(0,1,2)*4+(3,5,4,6,0,1,2,3,5,4,6)


def partition(proof,p,s,choice,root):
    legal=g.CTX.legal(p,s)
    saved=proof.coef
    stats=dict(count=0,deepest=0,leaves=0,margin_units=None)
    def visit(cell,depth):
        stats['count']+=1
        stats['deepest']=max(depth,stats['deepest'])
        proof.coef=cached(cell.tobytes())
        scores=proof.improve(p,s,True)
        if winner(scores,legal)==choice:
            margin=int(scores[choice,0])-max(int(scores[i,1]) for i in np.flatnonzero(legal)
                                            if i!=choice)
            assert margin>0
            stats['leaves']+=1
            stats['margin_units']=min(stats['margin_units'] or 2**63,margin)
            return True
        if depth==len(SPLITS):
            return False
        axis=SPLITS[depth]
        lo,hi=cell[axis]
        mid=(lo+hi)/2
        assert lo<mid<hi and mid-lo==hi-mid
        left=cell.copy()
        right=cell.copy()
        left[axis,1]=right[axis,0]=mid
        return visit(left,depth+1) and visit(right,depth+1)
    try:
        stats['proved']=visit(root,0)
    finally:
        proof.coef=saved
    return stats


def verify():
    old=json.loads((HERE/'support.json').read_bytes())['upper']
    covered=int(old['bits'],16)
    worlds=population(N)
    cell=quantized(direct_observe(quotient(BASE['core']['raw'])),12)
    x=solve(cell.mean(1))
    assert physical_witness(x) and contains(cell,direct_observe(x))
    a=actor(x)
    rows=[]
    with compiled() as lib:
        checker=Sharper(lib,box(cell),a)
        for i,p in enumerate(worlds):
            if (covered>>i)&1:
                continue
            tree=support(p,plan(p,a))
            ok=True
            for key,choice in tree.items():
                s=json.loads(key)
                if checker.choose(p,s)==choice:
                    continue
                item=partition(checker,p,s,choice,cell)
                print(i,s['tick'],item,file=sys.stderr,flush=True)
                rows.append(dict(world=i,tick=s['tick'],choice=choice,
                                 state_digest=sha256(key.encode()).hexdigest(),**item))
                ok=ok and item['proved']
            if ok:
                covered|=1<<i
    return dict(**meta('CLOSE.md','close.py','support.py','support.json','minimum.py',
                       'tight.cpp','tight.py','consequences.py','witness.py'),
                worlds=N,seed=WORLD_SEED,previous=old['verified'],verified=covered.bit_count(),
                bits=hex(covered),nodes=old['parent_nodes'],refined=rows,splits=SPLITS,unit=1/S)


if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,indent=2,allow_nan=False))
