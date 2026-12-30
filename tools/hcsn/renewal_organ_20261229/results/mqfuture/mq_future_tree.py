"""All starts allowed. A terminal is one complete effective mapping. Consider
immutable children with exactly one parent, charging every keyed change once.
"""
from pathlib import Path
import sys,json
from itertools import combinations
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_future_input import prepare,b

def prim(vertices):
    """Return insertion order and parent per node in a minimum Hamming tree."""
    n=len(vertices)
    if not n:return [],[]
    ceiling=1+max(vertices).bit_length()
    remaining=set(range(n));cost=[ceiling]*n;cost[0]=0
    parent=[None]*n;order=[]
    while remaining:
        u=min(remaining,key=lambda i:(cost[i],i))
        remaining.remove(u);order.append(u)
        for v in remaining:
            d=(vertices[u]^vertices[v]).bit_count()
            if d<cost[v]:cost[v]=d;parent[v]=u
    return order,parent

def verify_tree(vertices,order,parents):
    """Independent cycle test: no complete-graph edge is lighter than
    the heaviest edge of the corresponding path in the candidate tree.
    Also reconstruct every child by a keyed update from its immutable parent.
    """
    n=len(vertices)
    b.check(n and sorted(order)==list(range(n)) and len(parents)==n,'tree')
    links=[[] for _ in vertices];seen={};depth={};cost=0
    for j,v in enumerate(order):
        p=parents[v]
        if not j:
            b.check(p is None,'root')
            seen[v]=vertices[v];depth[v]=0;continue
        b.check(p in seen,'parent order')
        updated=seen[p];flip=vertices[p]^vertices[v]
        for k in b.bits(flip):updated^=1<<k
        b.check(updated==vertices[v] and seen[p]==vertices[p],'child or parent')
        seen[v]=updated;depth[v]=depth[p]+1
        w=flip.bit_count();cost+=w
        links[v].append((p,w));links[p].append((v,w))
    for i in range(n):
        stack=[(i,None,0)]
        while stack:
            v,prior,peak=stack.pop()
            if v>i:b.check(peak<=(vertices[i]^vertices[v]).bit_count(),'improving exchange')
            for x,w in links[v]:
                if x!=prior:stack.append((x,v,max(peak,w)))
    return dict(entries=cost,max_depth=max(depth.values()),nodes=n)

def profile(root,targets):
    vertices=[root]+sorted(set(targets)-{root})
    info=verify_tree(vertices,*prim(vertices))
    info['flat']=sum((v^root).bit_count() for v in vertices)
    return info

def crossing(vertices):
    leaves={}
    for i,v in enumerate(vertices):
        for k in b.bits(v):leaves[k]=leaves.get(k,0)|(1<<i)
    adj={k:set() for k in leaves}
    for v in vertices:
        for k,j in combinations(b.bits(v),2):
            x,y=leaves[k],leaves[j]
            if x&~y and y&~x:adj[k].add(j);adj[j].add(k)
    chosen=[]
    while True:
        active=[k for k,s in adj.items() if s]
        if not active:break
        k=min(active,key=lambda k:(len(adj[k]),k))
        j=min(adj[k],key=lambda j:(len(adj[j]),j))
        chosen.append((k,j))
        for v in (k,j):
            for t in adj[v]:adj[t].discard(v)
            adj[v].clear()
    b.check(len(set(x for pair in chosen for x in pair))==2*len(chosen),'matching')
    for k,j in chosen:
        x,y=leaves[k],leaves[j]
        b.check(x&y and x&~y and y&~x,'crossing')
    return len(leaves)+len(chosen),len(chosen)

def prefix(vertices):
    counts=Counter(k for v in vertices for k in b.bits(v))
    trie=set()
    for v in vertices:
        x=0
        for k in sorted(b.bits(v),key=lambda i:(-counts[i],i)):
            x|=1<<k;trie.add(x)
        b.check(x==v,'terminal')
    return len(trie)

def run(source,sealed):
    D,E,base,env,starts,old,colors=prepare(source,sealed)
    index={k:i for i,k in enumerate(env.E)}
    raw=[sum(1<<index[k] for k in e if k in index) for e in env.edits]
    targets=sorted(set(raw));full=(1<<len(index))-1
    before=profile(0,targets);after=profile(full,targets)
    lower,cross=crossing(targets)
    upper=prefix(targets)
    b.check(lower<=min(upper,before['entries']),'virtual ancestors')
    return dict(unique=len(targets),cases=len(raw),edited_keys=len(index),
                route_bits=(len(targets)-1).bit_length(),
                direct_per_case=sum(q.bit_count() for q in raw),
                retained_D=before,retained_committed=after,
                extra_ancestors_from_D=dict(crossing_pairs=cross,lower=lower,prefix_trie=upper,
                                             depth=max(v.bit_count() for v in targets)))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
