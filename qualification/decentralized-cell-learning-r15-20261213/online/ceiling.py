"""Maximum consistent decisions for a single, frozen signature-only policy. Uses answers."""
from collections import Counter
import json,hashlib,sys
from replay import encode,toolkit,owner,pending,writes,REASONS,np,simulator
from scipy.optimize import linprog

def conflict(cards):
    constraints=[]
    impossible=[]
    for i,row in enumerate(cards):
        labels=dict(row)
        if any(labels[x]!=y for x,y in row):
            impossible.append(i)
        else:
            constraints.append((i,labels))
    masks=[]
    for i,a in constraints:
        mask=sum(1<<k for k,(_,b) in enumerate(constraints) if any(a[x]!=b[x] for x in a.keys()&b.keys()))
        masks.append(mask)
    assert all(bool(m>>j&1)==bool(n>>i&1) for i,m in enumerate(masks) for j,n in enumerate(masks))
    return constraints,masks,impossible

def maximum(masks,positive):
    from functools import lru_cache
    @lru_cache(None)
    def solve(live):
        if not live:return 0
        v=max((j for j in range(len(masks)) if live>>j&1),key=lambda j:(live&masks[j]).bit_count())
        if not live&masks[v]:return live
        rest=live^(1<<v)
        a=solve(rest)
        b=(1<<v)|solve(rest&~masks[v])
        return max([a,b],key=lambda t:(t.bit_count(),(t&positive).bit_count()))
    result=solve((1<<len(masks))-1)
    return result,solve.cache_info().currsize

def separate(selected):
    # Require correct score to beat both other outputs and all unused zero rows.
    width=len(next(iter(selected)))+1
    A=[]
    for x,y in sorted(selected.items()):
        for k in range(4):
            if y==k:continue
            q=np.zeros((3,width),dtype=float)
            q[y]=[int(t) for t in x]+[1]
            if k<3:q[k]=-q[y]
            A.append(q.ravel())
    sol=linprog(np.zeros(3*width),-np.array(A),-np.ones(len(A)),bounds=(-128,128),method='highs')
    if not sol.success:
        return dict(status=sol.status)
    scale=(8<<24)/np.linalg.norm(sol.x.reshape(3,width),ord=np.inf)
    W=np.rint(sol.x*(scale*.9)).astype('i8').reshape(3,width)
    gap=int((np.array(A,dtype='i8')@W.ravel()).min())
    assert gap>0 and int(np.linalg.norm(W,ord=np.inf))<=(8<<24)
    return dict(status=0,gap=gap,digest=hashlib.sha256(W.astype('>i8').tobytes()).hexdigest())

def optimize(cards):
    rows,masks,internal=conflict(cards)
    positive=sum(1<<k for k,(_,r) in enumerate(rows) if any(r.values()))
    kept,nodes=maximum(masks,positive)
    selected={}
    for j,(_,targets) in enumerate(rows):
        if kept>>j&1:
            assert all(selected.get(x,y)==y for x,y in targets.items())
            selected.update(targets)
    check=[int(all(selected.get(x,0)==y for x,y in row)) for row in cards]
    assert sum(check)==kept.bit_count()
    return dict(tasks=len(cards),unique=len({x for row in cards for x,y in row}),self_conflict=len(internal),
                pairs=sum(v.bit_count() for v in masks)//2,states=nodes,ceiling=sum(check),
                positive=(kept&positive).bit_count(),linear=separate(selected))

def main(repo):
    db,tasks,Tool=toolkit(repo)
    full=[]
    for t in tasks:
        orders=pending(db,owner(db,t))
        inp=encode(t,orders)
        labels=dict(writes(t))
        assert labels.keys()<=orders.keys()
        full.append([(x,REASONS.index(labels[k])+1 if k in labels else 0) for x,k in zip(inp,orders,strict=True)])
    out={}
    for n in [1,6,18,55,61]:
        cards=[[(x[:n],y) for x,y in row] for row in full]
        out[str(n)]=optimize(cards)
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=2))
