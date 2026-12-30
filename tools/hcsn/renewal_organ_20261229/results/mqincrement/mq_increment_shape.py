"""Upper-witness shaping by color equalities. Final feasibility and
price are separately verified against the original unreduced cases."""
from mq_increment_core import *



def quotient(a,owners):
    names={x:i for i,x in enumerate(sorted(set(owners)))}
    order=[names[x] for x in owners]
    def image(mask):
        out=0
        for i in b.bits(mask):out|=1<<order[i]
        return out
    g=[0]*len(names)
    for i,nb in enumerate(a):g[order[i]]|=image(nb)
    b.check(all(not (j>>i)&1 for i,j in enumerate(g)),'invalid quotient')
    return g,image



def force(a,m,C):
    quota=C.bit_count()
    diff=[]
    for u in range(len(a)):
        if (a[u]&m).bit_count()<quota:continue
        if (a[u]&C)==C or clique(a,a[u]&m).bit_count()>=quota:
            diff.extend((u,v) for v in b.bits(m&~a[u]))
    return diff


def shape(G,terms,k):
    G=G.copy();ids=list(range(len(G)))
    from mq_increment_propagate import close
    while True:
        pools=[];full=(1<<len(G))-1
        for key,mask,quota in terms+[(-1,full,k)]:
            if mask.bit_count()<quota:continue
            witness=clique(G,mask)
            if witness.bit_count()==quota:pools.append((key,mask,witness))
        core,labels,links=close(G,pools)
        b.check(core is None,'impossible starting shape')
        if links:
            G,image=quotient(G,labels)
            ids=[image(1<<x).bit_length()-1 for x in ids]
            terms=[(j,image(m),cost) for j,m,cost in terms]
            continue
        diff=set()
        for key,m,W in pools:diff.update(force(G,m,W))
        if not diff:return ids
        for u,v in diff:
            b.check(u!=v,'invalid start')
            G[u]|=1<<v;G[v]|=1<<u
