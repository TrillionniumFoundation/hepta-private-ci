"""Minimal conflicts, arm covers and reference checks on bounded retrospective families."""
from rectangles import *

NAMES = tuple(t+k for t in STAGES for k in CLOCKS if t != 'C' or k != 'A')
BOTH = {'reflected':(-1,-1), 'original':(1,1)}
SPLIT = {**BOTH,'first_reflected':(-1,1),'second_reflected':(1,-1)}


def intersect(*lists):
    merged = [(-np.inf,np.inf,-np.inf,np.inf)]
    for rectangles in sorted(lists,key=len):
        store=[]
        for a,b,c,d in rectangles:
            for e,f,g,h in merged:
                if max(a,e)<min(b,f) and max(c,g)<min(d,h):
                    store.append((max(a,e),min(b,f),max(c,g),min(d,h)))
        merged=store
        if not merged:
            break
    return merged


def representative(rect):
    def mid(a,b):
        if a<0<=b:
            return 0.
        if np.isneginf(a):
            return b
        if np.isposinf(b):
            return np.nextafter(a,np.inf)
        z=(a+b)/2.
        return z if z>a else b
    a,b,c,d=rect
    return mid(a,b),mid(c,d)


def masks(entries, names):
    # One point from each rectangle corner is insufficient for intersections.
    # Sweep every upper bound on the first axis; the second axis is half-open.
    result={}
    events={}
    n=len(names)
    for j,k in enumerate(names):
        for a,b,c,d in entries[k]:
            events.setdefault(a, []).append((c,d,j,1))
            events.setdefault(b, []).append((c,d,j,-1))
    live={}
    for x,row in sorted(events.items()):
        active=np.zeros(n,dtype=int)
        bits=0
        if live and np.isfinite(x):
            for v,pairs in sorted(live.items()):
                if bits and np.isfinite(v):
                    result.setdefault(bits,(x,v))
                if bits and np.isposinf(v):
                    result.setdefault(bits,(x,np.nextafter(prev,np.inf)))
                for j,change in pairs.items():
                    active[j]+=change
                    if active[j]:
                        bits |= (1<<j)
                    else:
                        bits &= ~(1<<j)
                prev=v
        # Include unbounded intervals on the first axis with an interior point.
        elif live and np.isposinf(x):
            alternate=np.nextafter(last,np.inf)
            for v,pairs in sorted(live.items()):
                if bits:
                    result.setdefault(bits,(alternate,v if np.isfinite(v) else np.nextafter(prev,np.inf)))
                for j,change in pairs.items():
                    active[j]+=change
                    if active[j]:
                        bits |= (1<<j)
                    else:
                        bits &= ~(1<<j)
                prev=v
        for c,d,j,s in row:
            for bound, delta in ((c,s),(d,-s)):
                q=live.setdefault(bound,{})
                q[j]=q.get(j,0)+delta
                if q[j]==0:
                    del q[j]
                if not q:
                    del live[bound]
        last=x
    return result


def closure(top):
    reachable={0}
    for covered in top:
        m=covered
        while m:
            reachable.add(m)
            m=(m-1)&covered
    return reachable


def covers(sets, names):
    wanted=(1<<len(names))-1
    current={0:[]}
    while wanted not in current:
        new=current.copy()
        for state, witness in current.items():
            for mask,v in sets.items():
                new.setdefault(state|mask,witness+[(mask,v)])
        if len(new)==len(current):
            return None
        current=new
    return current[wanted]


def describe(sets,names):
    possible=closure(sets)
    cover=covers(sets,names)
    missing=[m for m in range(1,1<<len(names)) if m not in possible and all(
        m^(1<<j) in possible for j in range(len(names)) if m&(1<<j))]
    fmt=lambda m: [name for j,name in enumerate(names) if m&(1<<j)]
    return dict(max_simultaneous=max(v.bit_count() for v in possible),
                minimum_settings=None if not cover else len(cover),
                minimal_conflicts=len(missing),
                smallest_conflicts=[fmt(m) for m in missing if m.bit_count()==min(t.bit_count() for t in missing)][:15],
                cover=None if not cover else [dict(satisfied=fmt(m),arm=v[0],offsets=list(v[1])) for m,v in cover])


def group_report(results):
    out={}
    for stage in STAGES+['all']:
        names=tuple(n for n in NAMES if stage=='all' or n[0]==stage)
        summary={}
        fixed={}
        for arm in SPLIT:
            fixed[arm]={bits:(arm,example) for bits,example in masks(results[arm],names).items()}
            summary[arm]=describe(fixed[arm],names)
        for role,arms in [('uniform',BOTH),('per_right',SPLIT)]:
            merged={k:[r for a in arms for r in results[a][k]] for k in names}
            pooled=masks(merged,names)
            summary[role+'_global']=describe({bits:v for a in arms for bits,v in fixed[a].items()},names)
            summary[role+'_by_panel']=describe({bits:('panel_choice',pair) for bits,pair in pooled.items()},names)
            clock_rows={}
            for k in CLOCKS:
                members=[n for n in names if n[1]==k]
                if not members:
                    continue
                clock_rows[k]={}
                for a in arms:
                    shared=intersect(*(results[a][n] for n in members))
                    clock_rows[k][a]=len(shared)
            summary[role+'_clock_constraints']=clock_rows
        out[stage]=summary
    return out


def check_frozen(model,panels,record):
    out={}
    for name in [n for n in NAMES if n[0]=='N']:
        x=panels[name]
        ob=observe(x,model)
        ref=record['clocks'][name[1]]['arms']['transfer']
        hist=first_history(tables(ob,-1,-1),fr.TRANSFER[0])
        pred,stop=rows(hist,np.array([fr.TRANSFER[1]]))
        moves=tape(hist,stop[0])
        full=fr.forward(x,fr.evaluate_features(x,model),'transfer')
        check(np.array_equal(moves,full),'new routes disagree')
        sample=np.array(ref['closed'])[:,[0,3,4,5,6]]
        calc=np.column_stack([pred[0],(moves==1).sum((0,1)),(moves==-1).sum((0,1))])
        check(np.allclose(calc,sample,atol=1.e-10,rtol=0))
        out[name]={'checked_scenario_slots':moves.size,
                   'max_error':float(np.max(abs(sample-calc)))}
    return out


def run(archive,ticks):
    model,panels,record=load(archive,ticks)
    observed={n:observe(x,model) for n,x in panels.items()}
    results={}; counts={}
    for arm,(a,b) in SPLIT.items():
        results[arm],counts[arm]={},{}
        for name in NAMES:
            z=tables(observed[name],a,b)
            results[arm][name],counts[arm][name]=cells(z,panels[name])
    out=group_report(results)
    return dict(reference=check_frozen(model,panels,record), counts=counts, groups=out)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
