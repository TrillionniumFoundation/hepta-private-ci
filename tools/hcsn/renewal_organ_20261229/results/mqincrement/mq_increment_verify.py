"""Independent finite feasibility verifier. No optimization decisions from the
upper solver are used here. Check a sum budget by enumerating quota shares."""
from itertools import combinations_with_replacement
from collections import Counter
from mq_increment_core import *

def model(F,k,extras):
    a=F.G.copy()
    anchor=clique(a,(1<<len(a))-1)
    # Contact with one of these anchors represents the global color.
    b.check(anchor.bit_count()==k,'need an explicit complete primary palette')
    tests=[]
    slots=[]
    for j,m in enumerate(F.slots):
        lo=F.weight(m)
        if lo+extras.get(j,0)>=min(m.bit_count(),k):continue
        anchors=F.cache[m]
        for _ in range(extras.get(j,0)):
            z=1<<len(a)
            for i in b.bits(anchors):a[i]|=z
            a.append(anchors);anchors|=z
        slots.append((m,anchors))
    slots.append(((1<<len(a))-1,anchor))
    for m,witness in slots:
        tests.extend((i,tuple(b.bits(witness))) for i in b.bits(m&~witness))
    return a,tests

def unsat(F,k,extras,limit):
    a,tests=model(F,k,extras)
    n=len(a)
    def unify(assignment,covers,neighbors,u,v):
        for row in b.bits(covers[v]):assignment[row]=u
        covers[u]|=covers[v]
        neighbors[u]|=neighbors[v]
        covers[v]=0
    visited=0
    def walk(assignment,covers,neighbors):
        nonlocal visited
        visited+=1
        if visited>limit:return None
        while True:
            changed=False
            chosen=None
            for v,anchors in tests:
                x=assignment[v]
                if any(assignment[i]==x for i in anchors):continue
                options=[assignment[i] for i in anchors if not neighbors[x]&covers[assignment[i]]]
                if not options:return True
                if len(options)==1:
                    unify(assignment,covers,neighbors,x,options[0])
                    changed=True
                elif chosen is None or len(options)<len(chosen[1]):
                    chosen=x,options
            if not changed:break
        if chosen is None:return False
        x,options=chosen
        for y in options:
            u=assignment.copy();v=covers.copy();w=neighbors.copy()
            unify(u,v,w,x,y)
            ans=walk(u,v,w)
            if ans is not True:return ans
        return True
    ok=walk(list(range(n)),[1<<i for i in range(n)],a)
    return ok,visited

def all_allocations(F,k,slack,limit=10000):
    available=[j for j,m in enumerate(F.slots) if F.weight(m)<min(k,m.bit_count())]
    stats=Counter()
    for multipliers in combinations_with_replacement(available,slack):
        extra=Counter(multipliers)
        ok,n=(palette_unsat if k>6 else unsat)(F,k,extra,limit)
        stats[str(ok)]+=1
        stats['nodes']+=n
        stats['peak']=max(stats['peak'],n)
    return dict(stats)

def palette_unsat(F,k,extras,limit):
    # Enumerate named color subsets directly. These sets may be padded
    # if an allowance exceeds the colors actually used.
    from itertools import combinations
    rows=F.G
    full=(1<<k)-1
    domains=[full]*len(rows)
    for col,i in enumerate(b.bits(clique(rows,(1<<len(rows))-1))):domains[i]=1<<col
    tests=[]
    degree=[0]*len(rows)
    for j,g in enumerate(F.slots):
        z=F.weight(g);budget=z+extras.get(j,0)
        if budget>=min(k,g.bit_count()):continue
        possible=tuple(sum(1<<q for q in colors) for colors in combinations(range(k),budget))
        witness=list(b.bits(F.cache[g])) if z==budget else []
        group=list(b.bits(g))
        for i in group:degree[i]+=1
        tests.append((group,witness,possible))
    visited=0
    def search(d,checklist):
        nonlocal visited
        visited+=1
        if visited>limit:return None
        while True:
            before=d.copy();new=[]
            for i,m in enumerate(d):
                if not m:return True
                if m.bit_count()!=1:continue
                for j in b.bits(rows[i]):
                    d[j]&=~m
                    if not d[j]:return True
            for group,reps,choices in checklist:
                if reps:
                    for i in group:
                        possible=0
                        for v in reps:
                            if not (rows[i]>>v)&1:possible|=d[v]
                        d[i]&=possible
                        if not d[i]:return True
                permitted=[]
                all_seen=0
                for m in choices:
                    if any(not m&d[i] for i in group):continue
                    if reps and any(not any(d[v]&(1<<c) for v in reps) for c in b.bits(m)):continue
                    permitted.append(m);all_seen|=m
                if not permitted:return True
                for i in group:d[i]&=all_seen
                if reps and len(permitted)==1:
                    for c in b.bits(all_seen):
                        seen=[v for v in reps if d[v]&(1<<c)]
                        if not seen:return True
                        if len(seen)==1:d[seen[0]]=1<<c
                new.append((group,reps,permitted))
            checklist=new
            if d==before:break
        active=[i for i,m in enumerate(d) if m.bit_count()>1]
        if not active:return False
        i=min(active,key=lambda v:(d[v].bit_count(),-degree[v],-rows[v].bit_count(),v))
        for c in b.bits(d[i]):
            child=d.copy();child[i]=1<<c
            result=search(child,checklist)
            if result is not True:return result
        return True
    ok=search(domains,tests)
    return ok,visited


def audit_reduction(base,rows,k,live,removed,offset):
    """Recheck the certificate without optimizer masks. Each deleted vertex
    contributes its compulsory unit to every remaining isolated demand."""
    g,_=b.graph(rows)
    demand=list(p.deviations(base,rows))
    active=set(range(len(rows)));cost=0
    for i,replacement in removed:
        b.check(i in active,'deleted vertex')
        active.remove(i)
        relevant={(key,value) for key,value in demand[i].items()
                  if any(not (g[i]>>j)&1 and demand[j].get(key,object())==value for j in active)}
        cost+=len(demand[i])-len(relevant)
        if replacement is None:
            b.check(not relevant and sum((g[i]>>j)&1 for j in active)<k,'not free')
        else:
            t=replacement
            b.check(t in active and not (g[i]>>t)&1 and all(not ((g[i]>>j)&1) or (g[t]>>j)&1
                          for j in active),'neighborhood')
            b.check(relevant<=set(demand[t].items()),'demand subset')
    b.check(cost==offset and sorted(active)==live,'peeled offset')
    return True

def verify_clique(g,m):
    b.check(all((g[i]&m)==(m^(1<<i)) for i in b.bits(m)),'missing clique edge')
    return m.bit_count()

def forced_cover(a,pools):
    """Independent set-based proof replay. A quota-sized clique requires
    each other member to take the color of a compatible clique vertex."""
    owner=list(range(len(a)))
    groups={i:{i} for i in owner}
    neighbors={i:set(b.bits(a[i])) for i in owner}
    while True:
        prior=len(groups)
        for j,g,w in pools:
            verify_clique(a,w)
            b.check(w&g==w,'anchor')
            reps=list(b.bits(w))
            for v in b.bits(g^w):
                u=owner[v]
                if any(owner[r]==u for r in reps):continue
                may=[owner[r] for r in reps if groups[owner[r]].isdisjoint(neighbors[u])]
                if not may:return None
                if len(may)==1:
                    t=may[0]
                    for z in groups[t]:owner[z]=u
                    groups[u].update(groups.pop(t))
                    neighbors[u].update(neighbors.pop(t))
        if len(groups)==prior:return owner

def verify_tight(g,terms,k,limit=20):
    """Prove contradiction with independently checked cliques, equivalences
    and a palette exclusion rule. Does not rely on optimality of clique()."""
    q=0;merges=0;added=0
    while q<limit:
        q+=1;active=[]
        for j,m,quota in terms+[(-1,(1<<len(g))-1,k)]:
            w=clique(g,m);n=verify_clique(g,w)
            b.check(w&m==w,'clique outside protected set')
            if n>quota:return dict(rounds=q,merges=merges,edges=added,obstruction=[quota,n])
            if n==quota:active.append((j,m,w))
        groups=forced_cover(g,active)
        if groups is None:return dict(rounds=q,merges=merges,edges=added,obstruction='empty domain')
        named={j:i for i,j in enumerate(sorted(set(groups)))}
        if len(named)<len(g):
            merges+=len(g)-len(named)
            def project(mask):return sum(1<<v for v in {named[groups[i]] for i in b.bits(mask)})
            edges=[0]*len(named)
            for i,m in enumerate(g):edges[named[groups[i]]]|=project(m)
            b.check(all(not ((m>>i)&1) for i,m in enumerate(edges)),'bad equality')
            terms=[(j,project(m),n) for j,m,n in terms]
            g=edges;continue
        fresh=g.copy()
        for j,m,w in active:
            for i,nbr in enumerate(g):
                if (m&nbr).bit_count()<w.bit_count():continue
                y=clique(g,m&nbr)
                b.check(y&(m&nbr)==y,'external evidence')
                if verify_clique(g,y)>=w.bit_count():
                    b.check(not ((m>>i)&1),'clique obstruction not caught')
                    for u in b.bits(m&~fresh[i]):
                        fresh[i]|=1<<u;fresh[u]|=1<<i;added+=1
        b.check(fresh!=g,'unproven quota pattern')
        g=fresh
    raise ValueError('unproven quota pattern')

def verify_cuts(F,k,cuts,limit):
    from mq_increment_propagate import conditions
    pools=conditions(F,k)
    eligible=[j for j,m,w in pools if j>=0 and F.weight(m)<min(m.bit_count(),k)]
    for cut in cuts:
        active=[row for row in pools if row[0]<0 or row[0] in cut]
        b.check(forced_cover(F.G,active) is None,'insufficient cut')
    count=0;trials=[]
    for pattern in combinations_with_replacement(eligible,limit):
        count+=1
        if not all(set(pattern).intersection(c) for c in cuts):continue
        extra=Counter(pattern)
        terms=[(j,m,w.bit_count()+extra[j]) for j,m,w in pools if j>=0]
        trials.append(verify_tight(F.G,terms,k))
    b.check(count>0,'no quota considered')
    return dict(cuts=len(cuts),allocations=count,surviving=len(trials),disproofs=trials)

# Anonymous indices into the sorted binary consumer masks. These are candidate
# proofs only. Replay verifies all inequalities from the supplied graph.
ANCHOR_CUTS=[(132, 152), (164, 166), (150, 156, 198), (150, 183, 198), (150, 184, 198), (164, 167), (132, 203), (132, 205), (132, 157, 166, 204), (132, 157, 167, 204), (152, 157, 166), (157, 166, 205), (28, 205), (45, 163, 166, 205), (28, 203), (157, 167, 205), (157, 167, 203), (28, 45, 157), (44, 152, 163, 166), (45, 152, 158, 166), (45, 137, 152, 163, 167), (45, 137, 152, 157), (44, 137, 152, 157), (45, 137, 157, 205), (28, 45, 163, 166, 204)]

def anchored_bound(F,k,extra):
    active=[(j,m,F.weight(m)) for j,m in enumerate(F.slots) if F.weight(m)<min(k,m.bit_count())]
    eligible={j for j,m,q in active}
    for cut in ANCHOR_CUTS:
        b.check(set(cut)<=eligible,'invalid quota index')
        verify_tight(F.G,[t for t in active if t[0] in cut],k)
    seen=set();opens=[]
    def cover(relaxed):
        if relaxed in seen:return
        seen.add(relaxed)
        cut=next((c for c in ANCHOR_CUTS if relaxed.isdisjoint(c)),None)
        if cut is None:
            opens.append(relaxed);return
        if len(relaxed)<extra:
            for i in cut:cover(relaxed|{i})
    cover(frozenset())
    proofs=[]
    for q in opens:
        b.check(len(q)==extra,'incomplete support exploration')
        proofs.append(verify_tight(F.G,[(j,m,v+(j in q)) for j,m,v in active],k))
    return dict(cuts=len(ANCHOR_CUTS),nodes=len(seen),surviving=len(opens),disproofs=proofs)
