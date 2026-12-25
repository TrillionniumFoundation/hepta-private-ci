"""Projection and sparsity certificates for the retrospective 7-bit slot family."""
from slots import *
from concurrent.futures import ProcessPoolExecutor


def partitions(options):
    # Force Y and X into one group and Z into the other after confirming
    # the two conflicts. Assign W and A in all four possible ways.
    valid={k:list({r for _,r in v}) for k,v in options.items()}
    check(not intersect(valid['Y'],valid['Z']))
    check(not intersect(valid['X'],valid['Z']))
    def combinations(names):
        return sorted(set(intersect(*(valid[k] for k in names))))
    for w,a in product([False,True],repeat=2):
        left='YX'+('W' if w else '')+('A' if a else '')
        right='Z'+('' if w else 'W')+('' if a else 'A')
        yield (left,combinations(left)),(right,combinations(right))


def project_pair(left,right,axis):
    i=axis*2
    dl={r[i:i+2]:r for r in left}
    dr={r[i:i+2]:r for r in right}
    for (a,b),r1 in dl.items():
        for (c,d),r2 in dr.items():
            if max(a,c)<min(b,d):
                inter=(max(a,c),min(b,d))
                return [r[:i]+inter+r[i+2:] for r in (r1,r2)]
    return None


def policy(options,names,rect):
    x,y=representative(rect)
    selected={}
    for k in names:
        rule=min((rule for rule,(a,b,c,d) in options[k] if a<x<=b and c<y<=d),
                 key=lambda r:r.changes())
        selected[k]=rule
    return selected


def verify_assignment(model,p,options,names,rect):
    choices=policy(options,names,rect)
    assignment={n:choices[n[1]] for n in p if n[1] in choices}
    return witness(model,p,assignment,rect)


def minimum_cost(options,names):
    # Sweep separately by the flip count. At a fixed point, select the
    # smallest attainable cost for each clock then sum across clocks.
    keys=[(k,j) for k in names for j in range(4)]
    bycost={(k,j):[r for rule,r in options[k] if rule.changes()==j] for k,j in keys}
    best=None
    for mask,(x,y) in masks(bycost,keys).items():
        rules={}
        rectangles=[]
        for k in names:
            bits=[j for i,(q,j) in enumerate(keys) if q==k and mask&(1<<i)]
            if not bits:
                break
            cost=min(bits)
            rule,r=next((rule,r) for rule,r in options[k] if rule.changes()==cost
                        and r[0]<x<=r[1] and r[2]<y<=r[3])
            rules[k]=rule
            rectangles.append([r])
        if len(rules)==len(names):
            total=sum(rule.changes() for rule in rules.values())
            if not best or total<best[0]:
                best=total,intersect(*rectangles)[0]
    return best


def solve_axes(model,p,options):
    tests=[]
    minimum=None
    for (u,a),(v,b) in partitions(options):
        row={'groups':[u,v],'feasible':bool(a and b)}
        if a and b:
            for axis,name in enumerate(('b2','b1')):
                shared=project_pair(a,b,axis)
                row['shared_'+name]=None if not shared else [
                    verify_assignment(model,p,options,n,r) for n,r in zip((u,v),shared)]
            c,r=minimum_cost(options,u)
            d,t=minimum_cost(options,v)
            row['minimum_exceptions']=c+d
            if minimum is None or c+d<minimum[0]:
                minimum=c+d,[verify_assignment(model,p,options,n,rect) for n,rect in ((u,r),(v,t))]
        tests.append(row)
    count,certificate=minimum
    check(sum(Slots(r).changes() for group in certificate
              for r in group['rule_by_clock'].values())==count)
    check(sum(len(g['verification']) for g in certificate)==14)
    return dict(partitions=tests,minimum_total_exceptions=count,verification=certificate)


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    # Only two workers. Each numerical library runs with one BLAS thread.
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={k:pool.submit(clock_options,p,model,k) for k in 'YZXWA'}
        options={k:j.result() for k,j in jobs.items()}
    return solve_axes(model,p,options)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
