"""Exact structured fit for two positional cells with a known componentwise sum law."""
from collections import deque
from itertools import product
from random import Random

from context_reference import Context


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def factors(v,edges):
    """Solve a[p] XOR b[q] = label on the observed graph, anchored at a[0]=0."""
    require(type(v) is int and v in (2,4,8,16),"alphabet")
    adjacency=[[] for _ in range(2*v)]
    for x,y,label in edges:
        require(all(type(i) is int and 0<=i<v for i in (x,y,label)),"edge")
        adjacency[x].append((v+y,label))
        adjacency[v+y].append((x,label))
    code=[None]*(2*v)
    code[0]=0
    queue=deque([0])
    while queue:
        start=queue.popleft()
        for end,label in adjacency[start]:
            inferred=code[start]^label
            if code[end] is None:
                code[end]=inferred
                queue.append(end)
            elif code[end]!=inferred:
                raise ValueError("inconsistent cycle")
    require(None not in code,"disconnected")
    return code[:v],code[v:]


def basis(v,ids,scale):
    return tuple(-scale if (p&j).bit_count()%2 else scale for p in ids for j in range(v))


def compile_tree(v,edges,head=True):
    a,b=factors(v,edges)
    c=basis(v,range(v),1./v) if head else (0.,)*(v*v)
    return Context(v,v,basis(v,a,1.)+c+basis(v,b,1.))


def generate(v,index):
    rng=Random(52831000+1000*v+index)

    def perm():
        x=list(range(v))
        rng.shuffle(x)
        return x

    a,b,r=perm(),perm(),perm()
    independent=[perm() for _ in range(v)]
    pairs=list(product(range(v),repeat=2))
    rng.shuffle(pairs)
    tree=[]
    comp=list(range(2*v))
    for p,q in pairs:
        x,y=comp[p],comp[v+q]
        if x!=y:
            tree.append((p,q))
            comp=[x if k==y else k for k in comp]
    require(len(tree)==2*v-1,"tree")
    w=tuple(rng.uniform(-.5,.5) for _ in range(3*v*v))
    truth={(p,q):a[p]^b[q] for p,q in pairs}
    return pairs,tree,w,dict(group=truth,permuted={s:r[t] for s,t in truth.items()},
                             rowwise={(p,q):independent[p][q] for p,q in pairs})


def continuation(mapping,seed,steps):
    x,y=seed
    result=[]
    for _ in range(steps):
        x,y=y,mapping[x,y]
        result.append(y)
    return tuple(result)
