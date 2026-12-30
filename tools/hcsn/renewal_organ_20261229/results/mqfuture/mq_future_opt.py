"""Small exact subproblems and incumbent improvements using ordinary graph coloring."""
from collections import defaultdict,Counter
from itertools import combinations
import mq_branch as b,mq_branch_patch as p
from mq_future import color_masks,bipartition

def lift_k(rows,k):
    """Repeated low-degree peeling and domination. A returned coloring has
    k colors or fewer. None is inconclusive and never used as a lower proof.
    """
    a,_=b.graph(rows);live=(1<<len(a))-1;stack=[]
    while True:
        count=live.bit_count()
        while True:
            low=[v for v in b.bits(live) if (a[v]&live).bit_count()<k]
            if not low:break
            for v in low:stack.append((v,None));live^=1<<v
        for v in sorted(b.bits(live),key=lambda i:(a[i]&live).bit_count()):
            adj=a[v]&live
            if not adj:continue
            pivot=min(b.bits(adj),key=lambda j:(a[j]&live).bit_count())
            for u in b.bits((a[pivot]&live)^(1<<v)):
                if not (adj&~a[u]):
                    stack.append((v,u));live^=1<<v;break
        if not live or live.bit_count()==count:break
    kernel=[rows[i] for i in b.bits(live)]
    c=b.solve(kernel,node_limit=80)
    if c['upper']>k:return None
    out=[-1]*len(rows)
    for v,color in zip(b.bits(live),c['colors']):out[v]=color
    for v,u in reversed(stack):
        if u is None:
            blocked={out[j] for j in b.bits(a[v])}
            out[v]=next(i for i in range(k) if i not in blocked)
        else:out[v]=out[u]
    b.merge_groups(rows,out)
    return out

def reduce(rows,node_limit=200):
    """Delete dominated vertices on the current graph, restore colors in reverse.
    The induced lower bound certifies the full lower bound even without a peel log.
    """
    if not rows:return 0,[],[]
    a,seed=b.graph(rows)
    if not any(a):return 1,[0]*len(rows),[0]
    live=sum(1<<v for v,q in enumerate(a) if q)
    history=[]
    while True:
        changed=False
        for v in sorted(b.bits(live),key=lambda i:(a[i]&live).bit_count()):
            adj=a[v]&live
            if not adj:continue
            pivot=min(b.bits(adj),key=lambda i:(a[i]&live).bit_count())
            for u in b.bits((a[pivot]&live)^(1<<v)):
                if adj&~a[u]:continue
                live^=1<<v;history.append((v,u));changed=True;break
        if not changed:break
    vertices=list(b.bits(live))
    sub=[rows[v] for v in vertices]
    cert=b.solve(sub,node_limit=node_limit);b.verify(sub,cert)
    colors=[0]*len(rows)
    chosen=cert['colors']
    while len(set(chosen))>cert['lower']:
        new=lift_k(sub,len(set(chosen))-1)
        if new is None:break
        chosen=new
    for i,c in zip(vertices,chosen):colors[i]=c
    for i,j in reversed(history):colors[i]=colors[j]
    b.merge_groups(rows,colors)
    return cert['lower'],colors,[vertices[i] for i in cert['clique']]

def lower_entries(base,rows):
    owners=defaultdict(list)
    for i,r in enumerate(p.deviations(base,rows)):
        for item in r.items():owners[item].append(i)
    lower=gap=0
    for indices in owners.values():
        floor,cols,_=reduce([rows[i] for i in indices],node_limit=120)
        lower+=floor;gap+=len(set(cols))-floor
    return len(owners),lower,gap

def polish(base,rows,colors):
    """Swap entire connected components in each two-color restriction.
    Accept strict entry cost reductions only. No global optimality claim.
    """
    c=list(colors)
    b.merge_groups(rows,c)
    w=[tuple(r.items()) for r in p.deviations(base,rows)]
    counts=defaultdict(Counter);masks=defaultdict(int)
    for v,j in enumerate(c):
        masks[j]|=1<<v
        for f in w[v]:counts[f][j]+=1
    a,_=b.graph(rows)
    while True:
        changed=False
        for left,right in combinations(sorted(masks),2):
            unseen=masks[left]|masks[right]
            while unseen:
                frontier=unseen&-unseen;block=0
                while frontier:
                    block|=frontier;unseen^=frontier
                    nbr=0
                    for v in b.bits(frontier):nbr|=a[v]
                    frontier=nbr&unseen
                delta=Counter()
                for v in b.bits(block):
                    sign=1 if c[v]==right else -1
                    for f in w[v]:delta[f]+=sign
                price=0
                for f,d in delta.items():
                    if d:
                        x,y=counts[f][left],counts[f][right]
                        price+=(x+d>0)+(y-d>0)-(x>0)-(y>0)
                if price>=0:continue
                changed=True
                for f,d in delta.items():
                    counts[f][left]+=d;counts[f][right]-=d
                for v in b.bits(block):c[v]=right if c[v]==left else left
                masks[left]^=block;masks[right]^=block
        if not changed:break
    b.merge_groups(rows,c)
    return c

def simultaneous(base,rows):
    floor,c,witness=reduce(rows,node_limit=1000)
    cost=lambda ids:sum(map(len,p.shadows(base,rows,ids).values()))
    raw=cost(c)
    c=polish(base,rows,c)
    keys,lower,gap=lower_entries(base,rows)
    n=len(set(c));upper=cost(c)
    b.check(lower<=upper<=raw and floor<=n,'two-sided bounds')
    return dict(lower=floor,branches=n,clique=len(witness),distinct=keys,entry_floor=lower,
                raw=raw,entry_upper=upper,induced_gaps=gap),c

def peel(a,k):
    live=sum(1<<i for i,row in enumerate(a) if row)
    while True:
        nxt=sum(1<<i for i in b.bits(live) if (a[i]&live).bit_count()>=k)
        if live==nxt:return live
        live=nxt

def one_child(env,old,colors,expanded):
    """Change only case i, retaining every other case. Old optimum is exactly 3.
    Account separately for fixed color availability, and for free recoloring.
    """
    a,_=b.graph(old)
    masks=color_masks(colors)
    b.check(len(masks)==3 and len(b._greedy_clique(a,[]))>=3,'old lower')
    core=peel(a,2)
    stats=Counter()
    cache={}
    for i,new in enumerate(expanded):
        neighbors=a[i]
        for key in new.keys()-old[i].keys():
            b.check(key in env.E and new[key]==env.D.get(key),'new requirements off only')
            neighbors|=env.owners[key]
        b.check(not (neighbors>>i)&1,'self edge')
        feasible=[c for c in masks if not neighbors&c]
        if feasible:
            stats['same_branch' if any(c&(1<<i) for c in feasible) else 'move_only']+=1
            stats['three']+=1;continue
        stats['fixed_assignment_needs_four']+=1
        if bipartition(a,neighbors) is None:
            stats['non_bipartite_neighborhood']+=1;stats['four']+=1;continue
        # A vertex outside the old 2-core has at most one old neighbor when
        # peeled, plus the changed vertex. Each can be reinserted with 3 colors.
        signature=(i if (core>>i)&1 else -1,core&neighbors)
        if signature not in cache:
            subset=[old[v] for v in b.bits(core&~(1<<i))]+[new]
            lo,col,_=reduce(subset,node_limit=2000)
            if lo>=4:verdict='four'
            elif len(set(col))<=3:verdict='three'
            else:verdict='undecided'
            cache[signature]=verdict
        stats[cache[signature]]+=1
    b.check(stats['three']+stats['four']+stats['undecided']==len(old),'case counts')
    return dict(stats,old_core=core.bit_count(),reduced_instances=len(cache))
