"""Independent occupancy calculation and interval dual feasible functions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from heapq import heappush,heappop
from model import sha,canonical

TAIL=F(1,20)


def fingerprint(number):
    x=F(number)
    return sha((hex(x.numerator)+'/'+hex(x.denominator)).encode())


def number(x):
    """Enclose x by outward rounded decimal strings, with separate exact identity."""
    x=F(x)
    n=x.numerator*10**36
    l,r=divmod(n,x.denominator)
    def show(k):
        a,b=divmod(abs(k),10**36)
        return ('-' if k<0 else '')+str(a)+'.'+f'{b:036d}'
    z=dict(value=float(x),lo=show(l),hi=show(l+bool(r)),exact_sha256=fingerprint(x))
    if x.denominator.bit_length()+abs(x.numerator).bit_length()<=512:
        z['ratio']=str(x)
    return z


def policy(nodes,roots,g,eta,abstain):
    """Exact rational solve at one point. Include -eta/4 only once per completed path."""
    assert type(eta) is int
    v=[0]*len(nodes)
    plan=[0]*len(nodes)
    call=g*g
    ties=0
    for i in range(len(nodes)-1,-1,-1):
        _,c,p,options=nodes[i]
        def final(outcome):
            reward=g*outcome-c
            return reward-5*max(-reward-eta,0)
        success,fail=final(1),final(-1)
        common=25*eta*g
        y4=100*((g-p)*success+p*fail)-common
        y5=100*(p*success+(g-p)*fail)-common
        scores={4:y4,5:y5}
        if abstain:
            scores[0]=100*g*final(0)-common
        for a,d,edges in options:
            agg=sum(v[j]*w for w,j in edges if w)
            scores[a]=F(agg,d)
        value=max(scores.values())
        labels=[a for a,u in scores.items() if u==value]
        ties+=len(labels)>1
        plan[i]=min(labels)
        v[i]=value-call
    return F(sum(v[i] for i in roots),100*g*g*len(roots)),plan,ties


def occupancy(nodes,roots,g,plan,selection):
    """Push actual masses, accounting for every visit, then sort the combined tail once."""
    mass=[F(0)]*len(nodes)
    assert len(plan)==len(nodes)
    for j in selection:
        mass[roots[j]]=F(1,len(selection))
    losses=defaultdict(F)
    calls=terminal_calls=submitted=hit=F(0)
    chosen=Counter()
    for i,w in enumerate(mass):
        if not w:
            continue
        tick,c,p,options=nodes[i]
        a=plan[i]
        chosen[a]+=1
        calls+=w
        if a in (0,4,5):
            terminal_calls+=w*(tick+1)
            if a==0:
                losses[c]+=w
            else:
                submitted+=w
                good=w*F(p if a==5 else g-p,g)
                losses[c-g]+=good
                losses[c+g]+=w-good
                hit+=good
        else:
            (_,d,kids),=[z for z in options if z[0]==a]
            for weight,j in kids:
                mass[j]+=w*F(weight,d)
    pmf=sorted((l,v) for l,v in losses.items() if v)
    assert sum(v for l,v in pmf)==1 and terminal_calls==calls and calls>=1
    mean=-sum(F(l,g)*v for l,v in pmf)
    unfilled=TAIL
    worst=F(0)
    for l,v in reversed(pmf):
        take=min(v,unfilled)
        worst+=F(l,g)*take
        unfilled-=take
        if unfilled==0:
            break
    assert unfilled==0
    cvar=worst/TAIL
    cdf=F(0)
    lower=upper=None
    for l,v in pmf:
        cdf+=v
        if cdf>=1-TAIL and lower is None:
            lower=l
        if cdf>1-TAIL and upper is None:
            upper=l
    assert lower is not None and lower<=upper
    for x in {lower,upper}:
        threshold=F(x,g)+20*sum(v*F(l-x,g) for l,v in pmf if l>x)
        assert cvar==threshold
    j=mean-cvar/4-calls/100
    return dict(mean=mean,cvar=cvar,calls=calls,J=j,submit=submitted,correct=hit,
                lower=lower,upper=upper,pmf=pmf,chosen=chosen,
                root_stops=sum(plan[roots[j]]==0 for j in selection))


def report(v,g):
    facts={k:number(v[k]) for k in ('mean','cvar','calls','J','submit','correct')}
    pmf=v['pmf']
    return dict(**facts,support=len(pmf),root_stops=v['root_stops'],
                positive_history_counts=dict(v['chosen']),
                quantile_interval=[number(F(v[k],g)) for k in ('lower','upper')],
                distribution=sha(canonical([(l,fingerprint(x)) for l,x in pmf])))


def mixed(nodes,roots,g,plan):
    assert len(roots)==128
    a,b,m=[occupancy(nodes,roots,g,plan,s) for s in (range(64),range(64,128),range(128))]
    for k in ('mean','calls','submit','correct'):
        assert m[k]*2==a[k]+b[k]
    whole=Counter(dict(a['pmf']))+Counter(dict(b['pmf']))
    assert {l:x*2 for l,x in m['pmf']}==whole
    excess=m['cvar']-(a['cvar']+b['cvar'])/2
    assert excess>=0 and m['J']==(a['J']+b['J'])/2-excess/4
    return m,dict(plain=report(a,g),stress=report(b,g),mixture=report(m,g),
                  mixed_tail_excess=number(excess),policy_sha256=sha(bytes(plan)))


class Bound:
    """Independent intervals for terminal thresholds, with exact upward potential rounding."""
    def __init__(self,nodes,roots,g,precision):
        self.g=g
        self.nodes=nodes
        self.roots=roots
        self.scale=1<<precision
        self.call=g*g*self.scale
        self.den=100*self.call*len(roots)
        # Collapse isomorphic value subproblems; do not merge physical occupancy.
        cache={}
        index=[0]*len(nodes)
        packed=[]
        fees={}
        fee_values=[]
        for i in range(len(nodes)-1,-1,-1):
            tick,c,p,options=nodes[i]
            if c not in fees:
                fees[c]=len(fees)
                fee_values.append(c)
            s=max(p,g-p)
            endpoints=tuple((d,tuple((w,index[j]) for w,j in edges if w))
                            for a,d,edges in options)
            key=(fees[c],s,20*(g-s)<g,endpoints)
            if key not in cache:
                cache[key]=len(packed)
                packed.append(key)
            index[i]=cache[key]
        self.packed=packed
        self.fees=fee_values
        self.knots=sorted({c+u for c in fees for u in (-g,0,g)})
        self.start=[index[i] for i in roots]
        self.evaluations=0

    def upper(self,l,r,allow):
        """Terminal plus per-visit potentials upper-bound every strategy for l<=eta<=r."""
        assert l<=r
        self.evaluations+=1
        g,mult,call=self.g,self.scale,self.call
        tab=[]
        for c in self.fees:
            cut=min(r,max(l,c))
            stop=(-(100*c+500*max(0,c-cut)+25*cut)*g)*mult if allow else None
            row=[]
            for point in (c+g,c-g):
                z=min(r,max(l,point))
                a,b=max(c+g-z,0),max(c-g-z,0)
                left=-g*(100*(c+g+5*a)+25*z)*mult
                slope=100*(2*g+5*(a-b))*mult
                row.append((left,slope))
            tab.append((stop,row))
        v=[]
        for fee,s,high,options in self.packed:
            stop,lines=tab[fee]
            fixed,slope=lines[high]
            best=fixed+slope*s
            if allow and stop>best:
                best=stop
            for d,edges in options:
                if len(edges)==1:
                    u=v[edges[0][1]]
                else:
                    num=sum(w*v[j] for w,j in edges)
                    u=-((-num)//d)
                if u>best:
                    best=u
            v.append(best-call)
        return sum(v[i] for i in self.start)


def competitor(bound,anchor,allow):
    """Cover every non-anchor knot. Refine the largest dual bound until it closes."""
    grid=bound.knots
    k=grid.index(anchor)
    start=bound.evaluations
    heap=[]
    def push(a,b):
        if a<=b:
            u=bound.upper(grid[a],grid[b],allow)
            heappush(heap,(-u,a,b))
    push(0,k-1)
    push(k+1,len(grid)-1)
    visits=[]
    lower=None
    loc=None
    while heap:
        neg,a,b=heap[0]
        if lower is not None and (-neg)*lower.denominator<=lower.numerator*bound.den:
            break
        heappop(heap)
        if a==b:
            exact=policy(bound.nodes,bound.roots,bound.g,grid[a],allow)[0]
            residual=F(-neg,bound.den)-exact
            assert 0<=residual<=F(6*len(bound.roots),bound.den)
            visits.append((a,b,-neg,fingerprint(exact)))
            if lower is None or exact>lower or (exact==lower and grid[a]<loc):
                lower,loc=exact,grid[a]
        else:
            mid=(a+b)//2
            push(a,mid)
            push(mid+1,b)
    parts=sorted([*visits,*[(a,b,-u,'bound') for u,a,b in heap]])
    assert sorted([k]+[i for a,b,u,w in parts for i in range(a,b+1)])==list(range(len(grid)))
    assert all((-neg)*lower.denominator<=lower.numerator*bound.den for neg,a,b in heap)
    audit=dict(interval_evaluations=bound.evaluations-start,certified_knots=len(grid)-1,
               singleton_solves=len(visits),unexpanded_intervals=len(heap),
               widest_unexpanded=max((b-a+1 for _,a,b in heap),default=0),
               coverage=sha(canonical(parts)),competitor=number(F(loc,bound.g)),value=number(lower))
    return lower,loc,audit


def optimize(bound,initial,allow):
    attempts=[]
    while True:
        v,policy_ids,ties=policy(bound.nodes,bound.roots,bound.g,initial,allow)
        other,loc,stats=competitor(bound,initial,allow)
        if other>v:
            attempts.append(stats)
            initial=loc
            assert len(attempts)==1
            continue
        gap=v-other
        return v,initial,policy_ids,dict(best=number(v),threshold=number(F(initial,bound.g)),
            ties_including_unvisited=ties,unique_knot=gap>0,knot_gap=number(gap),
            value_subproblems=len(bound.packed),knots=len(bound.knots),
            grid_identity=sha(canonical(bound.knots)),
            dual_scale=str(bound.den),certificate=stats,prior=attempts)
