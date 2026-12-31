"""Exact finite minimax construction for one fallible ordered feedback per context."""
from functools import lru_cache
ALL=(1<<16)-1
def step(z,o,k,b):
    assert 1<=k<=15 and type(b) is bool
    no=(1<<k)-1
    mask=ALL^no if b else no
    return z&mask,(o&mask)|(z&~mask)
def cost(z,o,r):return z.bit_count()*(r+1)+o.bit_count()
@lru_cache(None)
def choose(z,o,r):
    assert not z&o and 0<=z<=ALL and 0<=o<=ALL and r>=0
    if (z|o).bit_count()<=1:return 0
    if r==0 or cost(z,o,r)>1<<r:return -1
    order=[]
    for k in range(1,16):
        a=step(z,o,k,False);b=step(z,o,k,True)
        masses=[cost(*side,r-1) for side in (a,b)]
        if max(masses)<=1<<(r-1):order.append((max(masses),k,a,b))
    for _,k,a,b in sorted(order):
        if choose(*a,r-1)>=0 and choose(*b,r-1)>=0:return k
    return -1

def build():
    m=next(r for r in range(4,13) if choose(ALL,0,r)>0)
    nodes=[];known={}
    def visit(z,o,r):
        if (z|o)==0:return -1
        key=(z,o,r)
        if key in known:return known[key]
        ident=len(nodes)
        known[key]=ident
        nodes.append(None)
        k=choose(z,o,r)
        assert k>=0
        a,b=[visit(*step(z,o,k,reply),r-1) for reply in (False,True)] if k else (-1,-1)
        nodes[ident]=(z,o,k,a,b,r)
        return ident
    assert visit(ALL,0,m)==0
    return m,nodes
if __name__=='__main__':
    from collections import Counter
    m,nodes=build()
    print(m,len(nodes),Counter(n[-1] for n in nodes),choose.cache_info())
    print([choose(ALL,0,i) for i in range(4,m+1)])
