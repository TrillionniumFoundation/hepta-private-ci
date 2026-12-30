"""Anonymous graph-edit branch certificates. Standard library, no dataset dependencies.
Each case is a mapping {opaque_key: requested_value}. None means an observed
absence (also usable as a tombstone); omitted keys are completely unconstrained.
"""
from collections import defaultdict
from hashlib import sha256
from itertools import groupby

def check(ok,msg):
    if not ok:raise ValueError(msg)

def walk(parent,edits,start,relations):
    """Trace a deterministic path through edits over parent. Includes first miss."""
    check(start is not None,'start')
    x=start;states=[x];reads={}
    for relation in relations:
        k=x,relation
        y=edits[k] if k in edits else parent.get(k)
        reads[k]=y;states.append(y)
        if y is None:break
        x=y
    return tuple(states),reads

def union(*rows):
    """Conjunction, rejecting contradictory local requirements."""
    out={}
    for row in rows:
        for k,v in row.items():
            check(k not in out or out[k]==v,'inconsistent requirements')
            out[k]=v
    return out

def requirements(parent,edits,start,relations,require_writes=True):
    states,reads=walk(parent,edits,start,relations)
    return union(reads,edits) if require_writes else reads

def matches(parent,overlay,row):
    """For a fixed effective overlay including any externally mandated extras."""
    return all((overlay[k] if k in overlay else parent.get(k))==v for k,v in row.items())

def merge_groups(rows,domains):
    """Keep groups indivisible. Raises on any within-group contradiction."""
    out={};owners=[]
    for row,d in zip(rows,domains,strict=True):
        if d not in out:out[d]={}
        g=out[d]
        for k,v in row.items():
            check(k not in g or g[k]==v,'conflicting fixed domain')
            g[k]=v
        owners.append(d)
    return out

def bits(v):
    while v:
        u=v&-v;yield u.bit_length()-1;v-=u

def graph(rows):
    """Integer adjacency bitsets, plus a clique from a single key."""
    table=defaultdict(dict);adj=[0]*len(rows)
    for i,row in enumerate(rows):
        for k,v in row.items():
            vals=table[k]
            vals[v]=vals.get(v,0)|(1<<i)
    clique=[0] if rows else []
    for vals in table.values():
        if len(vals)<2:continue
        all_rows=sum(vals.values())
        if len(vals)>len(clique):clique=[next(bits(g)) for g in vals.values()]
        for g in vals.values():
            other=all_rows^g
            for i in bits(g):adj[i]|=other
    return adj,clique

def stamp(adj):
    n=len(adj);h=sha256(n.to_bytes(8,'little'))
    for row in adj:h.update(row.to_bytes((n+7)//8,'little'))
    return h.hexdigest()

def partition(rows,domains):
    """Audit a fixed partition. The first_pair field contains indices only."""
    domains=list(domains);a,_=graph(rows)
    check(len(domains)==len(a),'domain count')
    masks=defaultdict(int)
    for i,g in enumerate(domains):masks[g]|=1<<i
    bad=set();pairs=affected=0;witness=None
    for i,g in enumerate(domains):
        conflicts=a[i]&masks[g]
        if conflicts:
            bad.add(g);affected+=1;pairs+=conflicts.bit_count()
            if witness is None:witness=[i,next(bits(conflicts))]
    return dict(groups=len(masks),bad_groups=len(bad),conflicting_pairs=pairs//2,
                touched=affected,faithful=(not bad),first_pair=witness)

def _greedy_clique(a,seed):
    deg=[v.bit_count() for v in a]
    best=list(seed)
    # Degree-first clique heuristics; never used as proof without edge checks.
    for start in sorted(range(len(a)),key=lambda i:-deg[i])[:24]:
        group=[start];pool=a[start]
        while pool and len(group)+pool.bit_count()>len(best):
            v=max(bits(pool),key=lambda i:((a[i]&pool).bit_count(),deg[i]))
            group.append(v);pool&=a[v]
        if len(group)>len(best):best=group
    return best

def _greedy(a,clique):
    n=len(a);color=[-1]*n;sat=[0]*n
    degree=[s.bit_count() for s in a]
    active={i for i in range(n) if a[i]}
    def setc(i,c):
        color[i]=c;active.discard(i)
        for j in bits(a[i]):sat[j]|=1<<c
    for c,i in enumerate(clique):setc(i,c)
    while active:
        i=max(active,key=lambda j:(sat[j].bit_count(),degree[j],-j))
        free=~sat[i]
        setc(i,(free&-free).bit_length()-1)
    return [max(v,0) for v in color]

def _try(a,clique,k,budget):
    """k-colorability with clique anchors, low-degree peeling and bounded DFS."""
    n=len(a);live=(1<<n)-1;anchors=sum(1<<i for i in clique)
    peeled=[]
    while True:
        discard=[v for v in bits(live^anchors) if (a[v]&live).bit_count()<k]
        if not discard:break
        for v in discard:live^=1<<v;peeled.append(v)
    remaining=live^anchors
    palette=[1<<i for i in clique]
    frames=[];trace=[]
    while remaining:
        if len(trace)>=budget:return None,None,len(trace)
        choice=None;best=(-1,-1)
        for v in bits(remaining):
            forbidden=sum(bool(mask&a[v]) for mask in palette)
            rank=forbidden,(a[v]&remaining).bit_count()
            if rank>best:best,choice=rank,v
            if forbidden==k:break
        v=choice;trace.append(v)
        options=[c for c,mask in enumerate(palette) if not mask&a[v]]
        if len(palette)<k:options.append(len(palette))
        frames.append([v,options[::-1],None])
        while frames:
            v,available,last=frames[-1]
            if last is not None:
                remaining|=1<<v
                palette[last]^=1<<v
                if palette[last]==0:
                    check(last==len(palette)-1,'canonical new color')
                    palette.pop()
            if not available:frames.pop();continue
            c=available.pop()
            if c==len(palette):palette.append(0)
            palette[c]|=1<<v
            frames[-1][2]=c;remaining^=1<<v
            break
        if not frames:return None,trace,len(trace)
    colors=[-1]*n
    for c,group in enumerate(palette):
        for v in bits(group):colors[v]=c
    for v in reversed(peeled):
        taken={colors[j] for j in bits(a[v])}
        colors[v]=next(c for c in range(k) if c not in taken)
    return colors,None,len(trace)

def solve(requirements,node_limit=200000):
    """Return an independently checkable coloring, clique and optional UNSAT tree.
    If the limit interrupts proof search, report a valid lower/upper gap.
    Only elaborated branching nodes count against node_limit.
    """
    check(type(node_limit) is int and node_limit>=0,'node limit')
    a,seed=graph(requirements)
    clique=_greedy_clique(a,seed)
    colors=_greedy(a,clique)
    proof=None;used=0
    upper=max(colors,default=-1)+1
    while len(clique)<upper:
        trial,trace,cost=_try(a,clique,upper-1,node_limit-used)
        used+=cost
        if trial is None:
            if trace is not None:proof={'k':upper-1,'preorder':trace}
            break
        colors=trial;upper=max(colors,default=-1)+1
    lower=len(clique) if proof is None else upper
    return dict(n=len(a),edges=sum(v.bit_count() for v in a)//2,graph=stamp(a),
                colors=colors,clique=clique,excluded=proof,branches_visited=used,
                lower=lower,upper=upper,optimal=(lower==upper))

def _verify_tree(a,clique,k,preorder):
    """Independent verifier. No solver recursion, saturation or peeling decisions."""
    picked={i:c for c,i in enumerate(clique)}
    pending=[];closed=False
    check(len(clique)<=k,'clique exceeds tested palette')
    for v in preorder:
        check(not closed and type(v) is int and 0<=v<len(a) and v not in picked,'invalid split')
        limit=min(k,len(set(picked.values()))+1)
        forbidden={color for u,color in picked.items() if (a[v]>>u)&1}
        options=[c for c in range(limit) if c not in forbidden]
        pending.append((v,options[::-1]))
        while pending:
            vertex,remaining=pending[-1];picked.pop(vertex,None)
            if remaining:
                picked[vertex]=remaining.pop()
                break
            pending.pop()
        closed=not pending
    check(closed,'incomplete disproof')

def verify(requirements,cert):
    """Return True or raise. Verifies feasibility and every claimed lower bound."""
    a,_=graph(requirements);n=len(a)
    check(cert['n']==n and cert['graph']==stamp(a),'graph binding')
    check(cert['edges']==sum(v.bit_count() for v in a)//2,'edge count')
    colors=cert['colors'];clique=cert['clique'];k=cert['upper']
    check(type(k) is int and 0<=k<=n and len(colors)==n,'palette count')
    check(all(type(c) is int and 0<=c<k for c in colors) and len(set(colors))==k,'palette')
    merge_groups(requirements,colors)
    check(all(type(i) is int and 0<=i<n for i in clique) and len(set(clique))==len(clique),'clique')
    mask=sum(1<<i for i in clique)
    check(all((a[i]&mask)==(mask^(1<<i)) for i in clique),'missing clique edge')
    lower=len(clique)
    if cert['excluded'] is not None:
        tree=cert['excluded']
        check(tree['k']==k-1 and k>0,'proof palette')
        _verify_tree(a,clique,k-1,tree['preorder'])
        lower=k
    check(cert['lower']==lower and cert['optimal']==(lower==k),'claimed bounds')
    return True
