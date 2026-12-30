"""Exact robust assignment for a finite batch, using Python integers only.

Public entry points: solve and verify. Fallback is None. Scores are strictly
positive, predeclared integer surpluses over fallback, not probabilities.
At most one selected key can affect each row. Inputs must not contain outcomes.
"""
from dataclasses import dataclass
from heapq import heappop, heappush


def check(v, msg):
    if not v:
        raise ValueError(msg)


def natural(x):
    return type(x) is int and x >= 0


def identifier(k):
    return natural(k) or (type(k) is str and len(k)>0)


@dataclass(frozen=True)
class _Batch:
    rows: tuple
    keys: tuple
    groups: tuple
    risk: tuple
    degree: tuple
    task: tuple
    names: tuple
    quota: tuple
    budget: int
    touch: int
    big: int
    prior: tuple
    previous: int


def _batch(rows,cells,budget,touch_cap,tasks,min_active,history):
    cells = tuple(cells)
    keys, group, lookup, risk = [], [], {}, []
    check(natural(budget) and cells,'nonempty cells and nonnegative budget required')
    for g,(members,r) in enumerate(cells):
        check(isinstance(members,(tuple,list,range)), 'ordered key group required')
        check(natural(r) and r <= len(members), 'impossible count cap')
        for k in members:
            check(identifier(k) and k not in lookup,'duplicate or invalid key')
            lookup[k] = len(keys)
            keys.append(k)
            group.append(g)
        risk.append(r)
    deg = [0]*len(keys)
    edges = []
    big = 1
    for row in rows:
        seen, arc = set(), []
        for key,score in row:
            check(identifier(key) and key in lookup and key not in seen,'key not unique in roster or row')
            check(natural(score) and score and (not arc or arc[-1][1]>=score),
                  'sort by nonincreasing positive integer surplus before calling')
            seen.add(key)
            k = lookup[key]
            deg[k] += 1
            arc.append((k,score))
        if arc:
            big += arc[0][1]
        edges.append(tuple(arc))
    N = len(edges)
    task = tuple(tasks) if tasks is not None else (0,)*N
    check(len(task)==N and all(map(identifier,task)), 'invalid task array')
    q = {} if min_active is None else dict(min_active)
    check(all(identifier(k) and natural(v) for k,v in q.items()),'task minimum')
    names = tuple(dict.fromkeys((*task,*q)))
    which = {t:i for i,t in enumerate(names)}
    touch = N if touch_cap is None else touch_cap
    check(natural(touch) and touch <= N,'invalid overall touch cap')
    old = {} if history is None else dict(history)
    check(all(identifier(k) and k in lookup and natural(v) for k,v in old.items()),
          'unlicensed or invalid history')
    prior = tuple(old.get(k,0) for k in keys)
    previous = sum(_risk(group,risk,prior))
    check(previous<=budget,'prior exposures already violate budget')
    return _Batch(tuple(edges),tuple(keys),tuple(group),tuple(risk),tuple(deg),
                  tuple(which[t] for t in task),names,tuple(q.get(t,0) for t in names),
                  min(budget,previous+touch),touch,big,prior,previous)


def _risk(groups,risk,values):
    by_group = [[] for _ in risk]
    for g,l in zip(groups,values):
        by_group[g].append(l)
    return [sum(sorted(v,reverse=True)[:r]) for v,r in zip(by_group,risk)]


def _thresholds(a):
    # The R-th largest cumulative load is a minimizing threshold. Its value
    # is between the R-th largest prior and prior-plus-degree upper bounds.
    # This avoids any enumeration over the size of historical counters.
    old = [[] for _ in a.risk]
    high = [[] for _ in a.risk]
    for d,g,h in zip(a.degree,a.groups,a.prior):
        old[g].append(h)
        high[g].append(h+d)
    grid = []
    for g,r in enumerate(a.risk):
        if r==0:
            grid.append([(max(high[g],default=0),0)])
        elif r==len(old[g]) or sum(x>0 for x in high[g])<=r:
            grid.append([(0,sum(old[g]))])
        else:
            low = sorted(old[g],reverse=True)[r-1]
            top = min(sorted(high[g],reverse=True)[r-1],a.budget//r)
            grid.append([(v,r*v+sum(max(0,h-v) for h in old[g]))
                         for v in range(top,low-1,-1)])
    def walk(i,remaining,prefix):
        if i==len(grid):
            yield prefix
            return
        for v,c in grid[i]:
            if c<=remaining:
                yield from walk(i+1,remaining-c,prefix+(v,))
    yield from walk(0,a.budget,())


def _overflow(a,t):
    occupied = sum(r*x for r,x in zip(a.risk,t))
    occupied += sum(max(0,h-t[g]) for h,g in zip(a.prior,a.groups))
    return a.budget-occupied


def _measure(a,plan):
    check(len(plan)==len(a.rows), 'wrong row count')
    load = [0]*len(a.keys)
    used = [0]*len(a.names)
    score = 0
    for i,k in enumerate(plan):
        if k is None:
            continue
        check(natural(k) and k in dict(a.rows[i]),'unavailable candidate')
        load[k] += 1
        used[a.task[i]] += 1
        score += dict(a.rows[i])[k]
    now = _risk(a.groups,a.risk,load)
    risks = _risk(a.groups,a.risk,[h+l for h,l in zip(a.prior,load)])
    met = sum(min(n,q) for n,q in zip(used,a.quota))
    return dict(touched=sum(used),affected_upper=sum(risks),affected_cells=risks,
                previous_affected_upper=a.previous,new_affected_upper=sum(now),
                peak=max(load,default=0),distinct=sum(d>0 for d in load),
                proxy=score,task_counts=used,quota_filled=met,quota_total=sum(a.quota),
                objective=score+met*a.big)


def _dual(a,w):
    """The verifier reconstructs all omitted row and overflow dual variables."""
    mu,eta,z = w['key'],w['task'],w['touch']
    check(len(mu)==len(a.keys) and len(eta)==len(a.names) and
          all(natural(v) for v in (*mu,*eta,z)),'bad dual variables')
    nu = max(mu,default=0)
    v = z*a.touch+sum(q*max(0,a.big-e) for q,e in zip(a.quota,eta))
    for row,h in zip(a.rows,a.task):
        v += max(0,max((s-mu[k]+eta[h]-z for k,s in row),default=0))
    b = [-nu*r for r in a.risk]
    bends = []
    for x,g,h in zip(mu,a.groups,a.prior):
        b[g] += x
        v -= x*h
        if h and x!=nu:
            bends.append((g,h,x-nu))
    return v+a.budget*nu,tuple(b),tuple(bends)


def _evaluate(line,t):
    return (line[0]+sum(d*x for d,x in zip(line[1],t))+
            sum(s*max(0,h-t[g]) for g,h,s in line[2]))


def _flow(a,t):
    """Shortest augmenting paths with exact reduced costs. Unselected rows
    require no path. A dummy return of unused capacity corresponds to zero."""
    S,T,H,Z = 0,1,2,3
    G = 4
    I = G+len(a.names)
    K = I+len(a.rows)
    V = K+len(a.keys)
    graph = [[] for _ in range(V)]
    pot = [0]*V
    bigcap = len(a.rows)+2
    def add(i,j,capacity,cost):
        f = [j,capacity,cost,len(graph[j])]
        graph[i].append(f)
        graph[j].append([i,0,-cost,len(graph[i])-1])
        return f
    add(S,H,a.touch,0)
    add(S,T,bigcap,0)
    for h,q in enumerate(a.quota):
        add(H,G+h,bigcap,0)
        if q:
            add(H,G+h,q,-a.big)
            pot[G+h] = -a.big
    refs = []
    for i,(row,h) in enumerate(zip(a.rows,a.task)):
        add(G+h,I+i,1,0)
        pot[I+i] = pot[G+h]
        links = []
        for k,s in row:
            edge = add(I+i,K+k,bigcap,-s)
            links.append((k,edge))
            pot[K+k] = min(pot[K+k],pot[I+i]-s)
        refs.append(links)
    for k,g in enumerate(a.groups):
        add(K+k,T,max(0,t[g]-a.prior[k]),0)
        add(K+k,Z,bigcap,0)
    add(Z,T,_overflow(a,t),0)
    pot[Z] = pot[T] = min(pot[K:],default=0)
    iterations = 0
    while True:
        dist = [None]*V
        prev = [None]*V
        heap = [(0,S)]
        dist[S] = 0
        while heap:
            d,u = heappop(heap)
            if d!=dist[u]:
                continue
            if u==T:
                break
            here = d+pot[u]
            for e in graph[u]:
                v,cap,cost,_ = e
                if cap:
                    nd = here+cost-pot[v]
                    if dist[v] is None or nd<dist[v]:
                        dist[v] = nd
                        prev[v] = (u,e)
                        heappush(heap,(nd,v))
        end = dist[T]
        check(end is not None and end>=0,'broken residual distances')
        if end:
            for v,d in enumerate(dist):
                pot[v] += end if d is None or d>end else d
        if pot[T] == pot[S]:
            break
        check(pot[T]<pot[S] and iterations<a.touch,'inconsistent augment')
        v = T
        while v!=S:
            u,e = prev[v]
            e[1] -= 1
            graph[v][e[3]][1] += 1
            v = u
        iterations += 1
    take = [next((k for k,e in links if e[1]<bigcap),None) for links in refs]
    witness = dict(key=[max(0,pot[T]-x) for x in pot[K:]],
                   task=[min(a.big,max(0,pot[H]-pot[G+h])) if q else 0
                         for h,q in enumerate(a.quota)],
                   touch=max(0,pot[H]-pot[T]))
    metrics = _measure(a,take)
    check(metrics['touched']==iterations and metrics['affected_upper']<=a.budget,
          'invalid primal')
    check(_evaluate(_dual(a,witness),t)==metrics['objective'],'duality gap')
    return take,metrics,witness


def _result(a,plan,metrics,witnesses,threshold_count):
    ok = metrics['quota_filled']==metrics['quota_total']
    return dict(feasible=ok,selection=[None if k is None or not ok else a.keys[k] for k in plan],
                best=metrics,tasks=list(a.names),thresholds=threshold_count,
                proof=dict(plan=plan,duals=witnesses))


def solve(rows,cells,budget,*,touch_cap=None,tasks=None,min_active=None,history=None):
    """Maximise integer surplus for complete batches, with optional quotas.

    rows[i]: score-sorted [(key, strictly positive integer surplus),...].
    cells: [(ordered_accepted_keys, simultaneous_error_upper),...].
    budget includes optional history={key: prior access count} and bounds
    cumulative visits to erroneous source keys. touch_cap separately
    bounds ALL touched rows in this batch. Quotas are lower bounds on selected row counts
    per task. If impossible, return no deployment and a deficit certificate.
    """
    a = _batch(rows,cells,budget,touch_cap,tasks,min_active,history)
    guess = [row[0][0] if row else None for row in a.rows]
    max_unrestricted = _measure(a,guess)
    if (max_unrestricted['touched']<=a.touch and
        max_unrestricted['quota_filled']==sum(a.quota) and
        max_unrestricted['affected_upper']<=a.budget):
        return _result(a,guess,max_unrestricted,[],0)
    incumbent = [None]*len(a.rows)
    best = _measure(a,incumbent)
    certificates,lines = [],[]
    count = 0
    for t in _thresholds(a):
        count += 1
        if any(_evaluate(line,t)<=best['objective'] for line in lines):
            continue
        cand,metric,dual = _flow(a,t)
        if metric['objective']>best['objective']:
            incumbent,best = cand,metric
        certificates.append(dual)
        lines.append(_dual(a,dual))
    check(count>0, 'empty threshold grid')
    return _result(a,incumbent,best,certificates,count)


def verify(rows,cells,budget,result,*,touch_cap=None,tasks=None,min_active=None,history=None):
    """Check feasibility and a global dual upper bound without rerunning flow."""
    a = _batch(rows,cells,budget,touch_cap,tasks,min_active,history)
    p = result['proof']['plan']
    v = _measure(a,p)
    check(v['affected_upper']<=a.budget and v['touched']<=a.touch,'cap exceeded')
    lines = [_dual(a,w) for w in result['proof']['duals']]
    count = 0
    if lines:
        for t in _thresholds(a):
            count += 1
            check(any(_evaluate(line,t)<=v['objective'] for line in lines),
                  'uncertified threshold')
    else:
        check(v['objective']==a.big-1+a.big*sum(a.quota),'no unrestricted proof')
    check(not lines or count>0,'empty threshold grid')
    check(result==_result(a,p,v,result['proof']['duals'],count),'bad receipt')
    return True
