"""Outcome-blind matching, hitting set witness and certified read overlap bounds."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from math import isqrt
from functools import lru_cache
from itertools import combinations

def ids(values):
    d={}
    return [d.setdefault(x,len(d)) for x in values]

def incidence(columns):
    n=len(columns[0])
    assert n and all(len(col)==n for col in columns)
    table=[ids(col) for col in columns]
    return [tuple(enumerate(items)) for items in zip(*table)]

def inverse(edges):
    inv=defaultdict(list)
    for i,row in enumerate(edges):
        for vertex in row:inv[vertex].append(i)
    return inv

def components(edges):
    parents=list(range(len(edges)))
    def head(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]]
            i=parents[i]
        return i
    for rows in inverse(edges).values():
        for i in rows[1:]:parents[head(i)]=head(rows[0])
    return sorted(Counter(head(i) for i in range(len(edges))).values(),reverse=True)

def bipartite(edges):
    inv=inverse(edges)
    left=[x for x in inv if x[0]==0]
    match={}
    def add(x,seen):
        for i in inv[x]:
            y=edges[i][1]
            if y in seen:continue
            seen.add(y)
            if y not in match or add(edges[match[y]][0],seen):
                match[y]=i
                return True
        return False
    for x in left:add(x,set())
    # All unmatched left nodes, then reach right nodes and return via matched edges.
    start=set(left)-{edges[i][0] for i in match.values()}
    work=list(start)
    reached=set()
    while work:
        x=work.pop()
        for i in inv[x]:
            y=edges[i][1]
            if y not in reached:
                reached.add(y)
                z=edges[match[y]][0]
                if z not in start:start.add(z);work.append(z)
    return sorted(match.values()),sorted((set(left)-start)|reached)

def pack(edges):
    if len(edges[0])==2:s,c=bipartite(edges)
    else:
        # Simple construction for these fixtures only. Never infer optimality
        # from a greedy solution without checking a same-size cover.
        allowed=min((set(col) for col in zip(*edges)),key=len)
        c=sorted(allowed)
        s=[]
        used=set()
        for i,row in enumerate(edges):
            if used.isdisjoint(row):
                s.append(i)
                used.update(row)
    assert len(s)==len(c)==len(set(c))
    assert len(set(v for i in s for v in edges[i]))==len(s)*len(edges[0])
    cover=set(c)
    assert all(cover.intersection(row) for row in edges)
    return s,c

def ceil(a,b):return -(-a//b)
def overlap(edges):
    # Minimize sum 1/q_i under A q <= 1. Bounds below certify a feasible
    # exponent vector and a dual value even if the iteration has not converged.
    inv=inverse(edges)
    n=len(edges)
    scale=1<<18
    gran=1<<26
    degree={v:len(lst) for v,lst in inv.items()}
    dominant=next((j for j in range(min(map(len,edges))) if all(
        e[j][0]==j and sum(v[0]==j for v in e)==1 and degree[e[j]]==max(degree[v] for v in e) for e in edges)),None)
    if dominant is not None:
        v=sum(degree[e[dominant]] for e in edges)
        return F(v),F(v)
    # Integral coordinate search on multipliers; exact certificates follow below.
    lam={v:0 for v in inv}
    sq=[0]*n
    for _ in range(12):
        for v,lst in inv.items():
            base=Counter(sq[i]-lam[v] for i in lst)
            lo,hi=-1,(len(lst)*scale)**2
            while hi-lo>1:
                x=(lo+hi)//2
                total=sum(cnt*gran*scale//max(1,isqrt(x+b)) for b,cnt in base.items())
                if total>gran:lo=x
                else:hi=x
            for i in lst:sq[i]+=hi-lam[v]
            lam[v]=hi
    assert all(sq[i]==sum(lam[v] for v in row)>0 for i,row in enumerate(edges))
    roots=[isqrt(x) for x in sq]
    # q_i = scale/(root_i+1) / factor. Round each load upward.
    loads=[ceil(scale*gran,r+1) for r in roots]
    peak=max(sum(loads[i] for i in lst) for lst in inv.values())
    primal=F(sum(r+1 for r in roots)*peak,scale*gran)
    dual=F(2*sum(roots)*scale-sum(lam.values()),scale**2)
    assert 0<dual<=primal
    return dual,primal

def blocks(edges):
    """Small nonuniform hypergraphs of complete tasks. Exact packing and hitting."""
    inv=inverse(edges)
    unseen=set(range(len(edges)))
    selected=[]
    cover=[]
    while unseen:
        first=min(unseen)
        stack=[first]
        nodes={first}
        while stack:
            for v in edges[stack.pop()]:
                for j in inv[v]:
                    if j not in nodes:nodes.add(j);stack.append(j)
        unseen-=nodes
        items=sorted(nodes)
        assert len(items)<=12
        best=()
        for size in range(1,len(items)+1):
            for pick in combinations(items,size):
                raw=[v for i in pick for v in edges[i]]
                if len(raw)==len(set(raw)):best=pick;break
            else:break
        selected.extend(best)
        supports=sorted(set(v for i in items for v in edges[i]))
        table={0:()}
        for v in supports:
            hit=sum(1<<i for i,j in enumerate(items) if v in edges[j])
            for bits,old in list(table.items()):
                new=bits|hit
                if new not in table or len(table[new])>len(old)+1:table[new]=old+(v,)
        cover.extend(table[(1<<len(items))-1])
    assert len(selected)<=len(cover)
    used=[v for i in selected for v in edges[i]]
    assert len(used)==len(set(used)) and all(set(cover).intersection(row) for row in edges)
    return sorted(selected),sorted(cover)
