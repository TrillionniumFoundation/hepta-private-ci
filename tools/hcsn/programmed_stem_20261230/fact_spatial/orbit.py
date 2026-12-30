"""Exact anchored graph isomorphism by finite minimization."""
from itertools import permutations
from routes import V


def keys(metadata):
    if metadata is None:return (None,None)
    n,edges,s,t,d,*_=metadata
    # Source and target remain an ordered pair. One permutation for every
    # assignment of the other vertices to indices 2,...,n-1.
    remaining=[i for i in range(n) if i not in (s,t)]
    images=[tuple((a+b*i)%4 for i in range(4)) for b in (1,-1) for a in range(4)]
    out=[None,None]
    for perm in permutations(remaining):
        rank={u:i for i,u in enumerate((s,t,*perm))}
        forward=[]
        for i,k,j in edges:
            u,v=rank[i],rank[j]
            if u>v:
                u,v,k=v,u,(k+2)%4
            forward.append((u,v,k))
        for a,rot in enumerate(images):
            code=(n,-1 if d is None else rot[d],tuple(sorted((u,v,rot[k]) for u,v,k in forward)))
            for which in ((0,1) if a==0 else (1,)):
                if out[which] is None or code<out[which]:
                    out[which]=code
    return tuple(out)
