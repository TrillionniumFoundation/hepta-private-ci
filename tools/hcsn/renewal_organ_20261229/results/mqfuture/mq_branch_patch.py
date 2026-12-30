"""Minimum logical override counts over an already edited effective map.
Not a physical-page or byte cost. No external graph access or solver dependencies.
"""
import mq_branch as b

def deviations(base,requirements):
    for row in requirements:
        yield {k:v for k,v in row.items() if base.get(k)!=v}

def shadows(base,requirements,colors):
    """Minimal overrides for the given partition. None is an explicit miss."""
    merged=b.merge_groups(requirements,colors)
    result={d:{k:v for k,v in row.items() if base.get(k)!=v} for d,row in merged.items()}
    b.check(all(b.matches(base,result[d],row) for d,row in merged.items()),'shadow replay')
    return result

def forced_groups(base,requirements):
    """To pay for each distinct deviation just once, all consumers of (k,v)
    must share a branch. Return connected components of these necessary equalities.
    """
    parent=list(range(len(requirements)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    first={}
    for i,d in enumerate(deviations(base,requirements)):
        for p in d.items():
            j=first.setdefault(p,i)
            u=root(i);v=root(j)
            if u!=v:parent[max(u,v)]=min(u,v)
    return [root(i) for i in range(len(parent))],len(first)

def compact(base,requirements,node_limit=200000):
    groups,lower=forced_groups(base,requirements)
    compatible=b.partition(requirements,groups)['faithful']
    if not compatible:return dict(distinct=lower,attainable=False)
    merged=b.merge_groups(requirements,groups)
    cert=b.solve(list(merged.values()),node_limit=node_limit)
    local=dict(zip(merged,cert['colors'],strict=True))
    assignment=[local[g] for g in groups]
    cost=sum(map(len,shadows(base,requirements,assignment).values()))
    b.check(cost==lower,'saturated lower bound')
    return dict(distinct=lower,attainable=True,colors=assignment,quotient=cert)

def verify(base,requirements,answer):
    groups,lower=forced_groups(base,requirements)
    compatible=b.partition(requirements,groups)['faithful']
    b.check(answer['distinct']==lower and answer['attainable']==compatible,'deviation bound')
    if compatible:
        merged=b.merge_groups(requirements,groups)
        c=answer['quotient']
        b.verify(list(merged.values()),c)
        local=dict(zip(merged,c['colors'],strict=True))
        b.check(answer['colors']==[local[g] for g in groups],'expansion')
        b.check(sum(map(len,shadows(base,requirements,answer['colors']).values()))==lower,'cost')
    return True

def _cuts(base,rows):
    """For each distinct local correction, derive a floor of one, two if any
    conflicting consumers, or three if they are not bipartite. Enumerate
    two-color orientations only when the whole local floor can fit this model.
    """
    a,_=b.graph(rows);index={}
    for v,changes in enumerate(deviations(base,rows)):
        for item in changes.items():index[item]=index.get(item,0)|(1<<v)
    lower=0;fixed=[];split=[];impossible_two=0
    for mask in index.values():
        if not any(a[v]&mask for v in b.bits(mask)):
            lower+=1;fixed.append(mask);continue
        seen=0;parts=[];bipartite=True
        while mask^seen:
            start=next(b.bits(mask^seen))
            sides=[1<<start,0];todo=[(start,0)];seen|=1<<start
            while todo:
                v,c=todo.pop()
                nbrs=a[v]&mask
                if nbrs&sides[c]:bipartite=False
                fresh=nbrs&~seen
                sides[1-c]|=fresh;seen|=fresh
                todo.extend((j,1-c) for j in b.bits(fresh))
            parts.append(sides)
        if bipartite:lower+=2;split.append(parts)
        else:lower+=3;impossible_two+=1
    return lower,fixed,split,impossible_two

def _unify(n,masks):
    parents=list(range(n))
    def root(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return i
    for mask in masks:
        if not mask:continue
        v=next(b.bits(mask))
        for j in b.bits(mask):
            x=root(v);y=root(j)
            if x!=y:parents[max(x,y)]=min(x,y)
    return [root(i) for i in range(n)]

def joint(base,requirements,node_limit=200000,attempt_limit=256):
    """Minimize branch count first, then override count. The two floors are
    certified. Only claim joint optimality when one assignment meets both.
    node_limit applies to each separate coloring search, not their sum.
    """
    from itertools import product,islice
    b.check(type(attempt_limit) is int and attempt_limit>=0,'attempt limit')
    cert=b.solve(requirements,node_limit=node_limit)
    lower,fixed,split,hard=_cuts(base,requirements)
    def measure(cols):return len(set(cols)),sum(map(len,shadows(base,requirements,cols).values()))
    chosen=cert['colors'];best=measure(chosen)
    flips=sum(len(t)-1 for t in split)
    attempts=0
    if not hard and best!=(cert['lower'],lower):
        orientations=islice(product((0,1),repeat=flips),attempt_limit)
        for orientation in orientations:
            attempts+=1
            masks=fixed.copy();vals=iter(orientation)
            for parts in split:
                pair=parts[0].copy()
                for comp in parts[1:]:
                    flag=next(vals)
                    pair[0]|=comp[flag];pair[1]|=comp[1-flag]
                masks.extend(pair)
            ids=_unify(len(requirements),masks)
            if not b.partition(requirements,ids)['faithful']:continue
            blocks=b.merge_groups(requirements,ids)
            reduced=b.solve(list(blocks.values()),node_limit=node_limit)
            mapping=dict(zip(blocks,reduced['colors'],strict=True))
            candidate=[mapping[i] for i in ids]
            score=measure(candidate)
            if score<best:chosen,best=candidate,score
            if best==(cert['lower'],lower):break
    return dict(ordinary=cert,colors=chosen,branches=best[0],entries=best[1],
                branch_floor=cert['lower'],entry_floor=lower,attempts=attempts,
                jointly_optimal=best==(cert['lower'],lower))

def verify_joint(base,requirements,cert):
    b.verify(requirements,cert['ordinary'])
    colors=cert['colors'];k=cert['branches']
    b.check(type(k) is int and 0<=k<=len(requirements) and len(colors)==len(requirements) and
            set(colors)==set(range(k)) and all(type(c) is int for c in colors),'colors')
    cost=sum(map(len,shadows(base,requirements,colors).values()))
    lower=_cuts(base,requirements)[0]
    b.check(cost==cert['entries'] and lower==cert['entry_floor'],'entries')
    b.check(cert['branch_floor']==cert['ordinary']['lower'] and k>=cert['branch_floor'],'branches')
    b.check(cert['jointly_optimal']==(lower==cost and k==cert['branch_floor']),'joint')
    return True
