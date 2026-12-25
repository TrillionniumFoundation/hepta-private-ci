"""Upper bound allowing a separate signed direction for every reachable slot.
Only use on retrospective panels. No returns enter the feature encoder.
"""
from switches import *


class Slots(tuple):
    def signs(self):
        return np.array(self[:4]),np.array([1,*self[4:]])

    def changes(self):
        # Hamming distance from closest baseline of one sign per right.
        f=int(sum(s>0 for s in self[:4]))
        q=int(sum(s>0 for s in self[4:]))
        return min(f,4-f)+min(q,3-q)


LAST=np.array(list(product([-1,1],repeat=3)), 'i1')
FIRST=list(product([-1,1],repeat=4))


def all_seconds(book,validate=None):
    # With two rights there is no such thing as a third action. The second
    # direction never affects stopping or another slot within that hour.
    edge,two=boundary(book[0])
    rects=[[] for _ in LAST]
    for j,b in enumerate(two):
        hist=first_history(book,b)
        side,one=boundary(hist[3])
        i,dir1,cash,potential,second,premium,cost=hist
        n=len(i)
        h=np.arange(n)[:,None]
        scenario=np.arange(12)[None,:]
        stop=np.full((len(one),n,12),4,'i1')
        for k in (3,2,1):
            stop=np.where(potential[None,:,k,:] > -one[:,None,None],k,stop)
        idx=np.minimum(stop,3)
        signed=(second*premium)[h,idx,scenario]
        execution_cost=cost[h,idx,scenario]
        dt=(G**(stop.astype(int)-i[None,:,None]))
        scale=(G**i)[None,:,None]
        # For each pattern of second-slot signs, compose net contributions
        # from the chosen slot. A missing settlement cannot become priced
        # under a side reversal.
        def payoff(orientation):
            p=np.where(stop<4,orientation*signed-execution_cost-FEES,0.)
            nd=(cash+dt*p.clip(-4,4)).clip(-4,4)*scale
            return np.stack((p+cash,nd),axis=-1)
        hi=payoff(1)
        lo=payoff(-1)
        base=lo.sum(1)
        delta=hi-lo
        scores=base[None]
        for k in range(3):
            change=np.where((stop==k+1)[:,:,:,None],delta,0.).sum(1)
            scores=scores+change[None]*(LAST[:,k,None,None,None]>0)
        margin=scores.min((2,3))
        passing=margin>1.e-10
        # Do not infer infeasibility from cancellation around the strict
        # positivity boundary of nontrivial paths.
        opened=((i<4)[:,None] & np.isfinite(cash)).any(0)
        if opened.all():
            near=np.argwhere(np.abs(margin)<1.e-10)
            for policy,l in near:
                mask=np.array([1,*LAST[policy],1])[stop[l]]
                direct=np.where((mask==1)[:,:,None],hi[l],lo[l]).sum(0)
                check(np.min(direct)<=0 or np.min(direct)>1.e-10)
                passing[policy,l]=np.min(direct)>1.e-10
        if validate is not None:
            moves=all_tapes(hist,stop)
            for q,last in enumerate(LAST):
                selected=np.where((np.arange(4)[None,:]>i[:,None])[:,:,None],
                                  moves*np.array([1,*last])[None,:,None],moves)
                direct=totals(validate,selected).sum(1)
                status=(direct[:,:,3]==0).all(1)&(direct[:,:,:2].min((1,2))>0)
                check(np.array_equal(passing[q],status),'slot replay')
        for policy in np.flatnonzero(passing.any(1)):
            changes=np.diff(np.r_[False,passing[policy],False].astype(int))
            for l,r in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)):
                rects[policy].append((edge[j],edge[j+1],side[l],side[r]))
    return rects


def clock_options(p,model,key):
    # Settings for a given clock must be identical in all periods.
    order={'W':'NFC','X':'NFC','Y':'NCF','Z':'NCF','A':'NF'}[key]
    panels={t:p[t+key] for t in order}
    ob={t:observe(x,model) for t,x in panels.items()}
    options=[]
    for first in FIRST:
        common=[[(-np.inf,np.inf,-np.inf,np.inf)] for _ in LAST]
        for t in order:
            choices=all_seconds(tables(ob[t],first,1),panels[t] if key=='X' else None)
            common=[intersect(u,v) for u,v in zip(common,choices)]
            if not any(common):
                break
        for last,rows_ in zip(LAST.tolist(),common):
            rule=Slots(first+tuple(last))
            options.extend((rule,r) for r in rows_)
    return options


def solve(p,model,options):
    entries={k:[r for _,r in v] for k,v in options.items()}
    reachable={m:('slot',pair) for m,pair in masks(entries,CLOCKS).items()}
    cover=covers(reachable,CLOCKS)
    verified=[]
    for mask,(_,point) in cover:
        assignment={}
        rectangles=[]
        for j,key in enumerate(CLOCKS):
            if not mask&(1<<j):
                continue
            rule,r=min(((rule,r) for rule,r in options[key]
                        if r[0]<point[0]<=r[1] and r[2]<point[1]<=r[3]),key=lambda t:t[0].changes())
            rectangles.append([r])
            assignment.update({name:rule for name in p if name.endswith(key)})
        verified.append(witness(model,p,assignment,intersect(*rectangles)[0]))
    check(set(k for v in verified for k in v['verification'])==set(p))
    return dict(stats=describe(reachable,CLOCKS),verified=verified)


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    options={}
    sizes={}
    for k in 'XWAZY':
        options[k]=clock_options(p,model,k)
        viable=set(r for r,_ in options[k])
        sizes[k]={'rules':len(viable),'cells':len(options[k]),
                  'minimum_exceptions':min(r.changes() for r in viable)}
        print(k,sizes[k],file=sys.stderr,flush=True)
    levels={}
    for cap in range(4):
        subset={k:[(rule,r) for rule,r in v if rule.changes()<=cap] for k,v in options.items()}
        if any(not v for v in subset.values()):
            continue
        levels[cap]=solve(p,model,subset)
    return dict(attempts_per_clock=128, intersection=sizes, maximum_exceptions=levels)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
