"""All nonnegative equal byte and poll prices by exact upper hulls."""
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_tree.optimize import build


def frontier(vectors):
    # Keep only efficient exposed endpoints for nonnegative prices.
    f = []
    for c,g in sorted(set(vectors),key=lambda v:(v[0],-v[1])):
        if f and (c==f[-1][0] or g<=f[-1][1]):
            continue
        while len(f)>=2:
            a,x = f[-2]
            b,y = f[-1]
            if (y-x)*(c-b)>(g-y)*(b-a):
                break
            f.pop()
        f.append((c,g))
    check(f,"nonempty")
    return f


def add(chains):
    c = g = 0
    edges = []
    for h in chains:
        c += h[0][0]
        g += h[0][1]
        edges.extend((v-u,y-x) for (u,x),(v,y) in zip(h,h[1:]))
    edges.sort(key=lambda e:F(e[1],e[0]),reverse=True)
    out = [(c,g)]
    for dc,dg in edges:
        c += dc
        g += dg
        if len(out)>1 and (out[-1][1]-out[-2][1])*dc==(out[-1][0]-out[-2][0])*dg:
            out.pop()
        out.append((c,g))
    return out


def all_prices(start,nodes):
    values = {}
    for node in reversed(nodes):
        offered = [(node.bill,node.weight*v) for v,k in node.outcomes]
        if node.children:
            offered += add(values.pop(s) for s in node.children.values())
        values[node] = frontier(offered)
    check(len(values)==1,"tree")
    return values[start]


def comparators(support):
    totals = [(0,0)]*len(support[0][1])
    individual = []
    for weight,options in support:
        local = [(weight*c,weight*g) for g,c in options]
        totals = [(a+b,x+y) for (a,x),(b,y) in zip(totals,local,strict=True)]
        individual.append(frontier(local))
    return totals,frontier(totals),add(individual)


def optimum(h,p):
    return max(g-p*c for c,g in h)


def slopes(h):
    return [F(y-x,b-a) for (a,x),(b,y) in zip(h,h[1:])]


def report(h,weight):
    check(h[0]==(0,0),"baseline")
    slopes_desc = slopes(h)
    check(all(u>v>0 for u,v in zip(slopes_desc,slopes_desc[1:])),"strict thresholds")
    return dict(intercepts=slopes_desc,vertices=h,
                threshold=slopes_desc[0] if slopes_desc else F(),
                free_mean=F(h[-1][1],weight))


def choose(start,nodes,p):
    # Independent single-price recurrence. Prefer a smaller bill for equal utility.
    u,d = p.numerator,p.denominator
    chosen = {}
    def rank(v):
        c,g = v
        return g*d-c*u,-c
    for node in reversed(nodes):
        candidates = [(node.bill,node.weight*v) for v,k in node.outcomes]
        if node.children:
            c,g = map(sum,zip(*(chosen.pop(k) for k in node.children.values()),strict=True))
            candidates.append((c,g))
        index = max(range(len(candidates)),key=lambda i:rank(candidates[i]))
        node.decision = index if index<len(node.outcomes) else -1
        chosen[node] = candidates[index]
    return chosen[start]


def ratio(start,nodes,h):
    p = F(0)
    steps = []
    while True:
        c,g = choose(start,nodes,p)
        check(g-p*c==optimum(h,p),"independent optimum")
        steps.append((p,c,g))
        if g-p*c==0:
            break
        check(g>p*c and c>0,"strict progress")
        p = F(g,c)
    check(p==(F(h[1][1],h[1][0]) if len(h)>1 else F()),"same critical price")
    return steps


def witness(start,nodes,profiles,p,h):
    c,g = choose(start,nodes,p)
    records = []
    for weight,tape in profiles:
        node = start
        for op,options,obs in tape:
            check(op==node.op,"trace replay")
            if node.decision<0:
                node = node.children[obs]
            else:
                v,wire,rounds,last = options[node.decision]
                records.append((weight,wire,rounds,v,last))
                break
    check(len(records)==len(profiles),"coverage")
    units = start.weight
    exposure = sum(w*b for w,b,r,v,j in records)
    queries = sum(w*r for w,b,r,v,j in records)
    gross = sum(w*v for w,b,r,v,j in records)
    gain = [v-p*(b+r) for w,b,r,v,j in records]
    check((exposure+queries,gross)==(c,g) and
          sum(row[0]*net for row,net in zip(records,gain,strict=True))==optimum(h,p),"bill and utility")
    lengths = [0]*3
    for (w,b,r,v,j),margin in zip(records,gain,strict=True):
        lengths[(margin>0)-(margin<0)+1] += w
    return dict(price=p,gross=F(gross,units),mean=(gross-p*c)/units,wire=F(exposure,units),
                rounds=F(queries,units),worst=min(gain),best=max(gain),share=[F(v,units) for v in lengths],
                activated=F(sum(w for w,b,r,v,j in records if b+r),units),digest=root(records))


def analyze(profiles,support,old,reverse=False):
    start,nodes,branches = build(profiles[::-1] if reverse else profiles)
    check((len(nodes),branches,start.weight)==(old["nodes"],old["branches"],old["measure"]),"same histories")
    h = all_prices(start,nodes)
    cut,single,perfect = comparators(support)
    measure = start.weight
    report0 = dict(shared=report(h,measure),fixed=report(single,measure),
                   separate=report(perfect,measure),measure=measure)
    # Piecewise linear comparisons at every joint corner.
    for price in [F(),*slopes(h),*slopes(single),*slopes(perfect)]:
        check(optimum(single,price)<=optimum(h,price)<=optimum(perfect,price),"order")
    training = {}
    for amount,r in old["prices"].items():
        price = int(amount)
        c,g = cut[r["k"]]
        training[amount] = dict(m=r["k"],cost=F(c,measure),gain=F(g,measure),mean=F(g-price*c,measure))
        for table,target in ((h,r["records"]["None"]["mean"]),(single,r["best_fixed"]),
                             (perfect,r["omniscient"]),([cut[r["k"]]],r["training"])):
            check(F(optimum(table,price),measure)==F(target),"old probe")
    critical = report0["shared"]["threshold"]
    report0.update(training=training,ratio=ratio(start,nodes,h))
    report0["checks"] = {label:witness(start,nodes,profiles,x,h)
                         for label,x in (("free",F()),("half",critical/2),("break",critical))}
    return report0
