"""Exact bounds for agreement gates, with no assumption of channel independence."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from math import comb, expm1, log


def need(ok,label):
    if not ok:
        raise ValueError(label)


def interval(n,passes,r):
    """Attainable extrema for counts of rows with at least r approvals, k in {2,3}."""
    k=len(passes)
    need(type(n) is int and n>=0 and k in (2,3) and type(r) is int and 1<=r<=k,"shape")
    need(all(type(v) is int and 0<=v<=n for v in passes),"counts")
    total=sum(passes)
    if r==k:
        return max(0,total-(k-1)*n),min(passes)
    if r==1:
        return max(passes),min(n,total)
    def upper(x):
        return min(n,sum(x)//2,sum(x)-max(x))
    return n-upper([n-v for v in passes]),upper(passes)


def triple(n,singles,pairs):
    """Pair order is 01, 02, 12. A nonempty interval certifies joint realizability."""
    need(len(singles)==len(pairs)==3,"three channels")
    interval(n,singles,3)
    interval(n,pairs,3)
    a,b,c=singles
    x,y,z=pairs
    lo=max(0,x+y-a,x+z-b,y+z-c)
    hi=min(x,y,z,n-a-b-c+x+y+z)
    need(lo<=hi,"incompatible overlaps")
    return lo,hi


def atoms(n,singles,pairs,t):
    lo,hi=triple(n,singles,pairs)
    need(type(t) is int and lo<=t<=hi,"triple")
    a,b,c=singles
    x,y,z=pairs
    return (n-a-b-c+x+y+z-t,a-x-y+t,b-x-z+t,x-t,c-y-z+t,y-t,z-t,t)


def margins(hist):
    k={4:2,8:3}[len(hist)]
    count=lambda i:sum(v for mask,v in enumerate(hist) if mask&i==i)
    single=tuple(count(1<<i) for i in range(k))
    pair=tuple(count((1<<i)|(1<<j)) for i,j in combinations(range(k),2))
    outcomes=tuple(sum(v for mask,v in enumerate(hist) if mask.bit_count()>=r) for r in range(1,k+1))
    return single,pair,outcomes


def histograms(n,d):
    for cuts in combinations(range(n+d-1),d-1):
        ends=(-1,*cuts,n+d-1)
        yield tuple(b-a-1 for a,b in zip(ends,ends[1:]))


def exhaustive(stop=10):
    total=classes=paired=0
    examples={}
    for k in (2,3):
        for n in range(stop+1):
            by=defaultdict(set)
            joint=defaultdict(set)
            for hist in histograms(n,1<<k):
                total+=1
                s,p,z=margins(hist)
                for r,v in enumerate(z,1):
                    by[(s,r)].add(v)
                    if (n,s[0]) in ((8,4),(10,9)) and len(set(s))==1 and r>=2:
                        for label,extreme in zip(("lo","hi"),interval(n,s,r),strict=True):
                            if v==extreme:
                                examples.setdefault(f"{n}_{r}_of_{k}_{label}",hist)
                if k==3:
                    joint[(s,p)].add(hist[-1])
                    need(hist==atoms(n,s,p,hist[-1]),"cell reconstruction")
            need(len(by)==k*(n+1)**k,"missing marginals")
            for (s,r),values in by.items():
                need((min(values),max(values))==interval(n,s,r),"sharpness")
            for (s,p),values in joint.items():
                lo,hi=triple(n,s,p)
                need(values==set(range(lo,hi+1)),"joint support")
            classes+=len(by)
            paired+=len(joint)
    return dict(max_group_size=stop,histograms=total,marginal_quota_classes=classes,
                marginal_and_pair_classes=paired,extreme_histograms=examples)


def share(bad,good):
    return str(F(bad,bad+good)) if bad+good else None


def gate_range(bad,good):
    lb,ub=bad
    lg,ug=good
    if not ub+ug:
        return [None,None]
    return [share(lb,ug) if ug else "1",share(ub,lg) if ub else "0"]


def independent(p,k,r):
    return sum(comb(k,i)*p**i*(1-p)**(k-i) for i in range(r,k+1))


def examples():
    out={}
    for k,r in ((2,2),(3,3),(3,2)):
        bad=interval(8,(4,)*k,r)
        good=interval(10,(9,)*k,r)
        model=[]
        for shared in (F(0),F(1,2),F(1)):
            p=shared+(1-shared)*independent(F(1,2),k,r)
            q=shared+(1-shared)*independent(F(9,10),k,r)
            model.append(dict(copy_branch=str(shared),pass_bad=str(p),pass_good=str(q),
                              bad_given_pass=share(8*p,10*q)))
        out[f"{r}_of_{k}"]=dict(bad_count=bad,good_count=good,
                                 finite_bad_fraction=gate_range(bad,good),hypothetical_mixture=model)
    parity=[]
    for t in range(3):
        h=atoms(8,(4,4,4),(2,2,2),t)
        s,p,z=margins(h)
        need(s==(4,)*3 and p==(2,)*3 and z[-1]==t and z[1]==6-2*t,"pairwise independence")
        parity.append(dict(histogram=h,all_three=t,two_or_more=z[1]))
    return dict(gates=out,pairwise_independent_bad=parity,
        false_by_filtered_count=[dict(accepted=i,bad=[max(0,i-10),min(i,8)]) for i in range(19)])


def miss_probability(n,errors,audited):
    need(0<=audited<=n and 0<=errors<=n,"sample")
    return F(comb(n-errors,audited),comb(n,audited))


def hit_classes(n,counts,m):
    need(min(counts)>0 and sum(counts)<=n and 0<=m<=n,"disjoint classes")
    return sum((-1)**k*miss_probability(n,sum(part),m) for k in range(len(counts)+1)
               for part in combinations(counts,k))


def sampling():
    goal=F(19,20)
    tests={}
    for n,e in ((18,8),(18,1),(80,1),(144,1)):
        m=next(m for m in range(n+1) if 1-miss_probability(n,e,m)>=goal)
        tests[f"{n}_with_{e}"]=dict(m=m,hit=str(1-miss_probability(n,e,m)),
                                     previous=str(1-miss_probability(n,e,m-1)))
    m=next(m for m in range(19) if hit_classes(18,(3,3,2),m)>=goal)
    # Enumerate actual audit subsets on an abstract partition of 18, sizes 3,3,2,10.
    for size in (m-1,m):
        hits=sum(all(set(part)&s for s in (set(range(3)),set(range(3,6)),{6,7}))
                 for part in combinations(range(18),size))
        need(F(hits,comb(18,size))==hit_classes(18,(3,3,2),size),"audit arithmetic")
    n=next(i for i in range(1,1000) if F(99,100)**i<=F(1,20))
    return dict(fixed_random_inspection=tests,
        all_three_types=dict(m=m,hit=str(hit_classes(18,(3,3,2),m)),
                             previous=str(hit_classes(18,(3,3,2),m-1))),
        hypothetical_iid_zero_95={str(i):-expm1(log(.05)/i) for i in (8,10,80,n)},
        zero_iid_for_1pct=n)


def dependence_scenarios():
    # Hypotheses only. Two votes use source A, one vote uses an independent source B.
    cases=[]
    for quota in (2,3):
        by_class=[]
        for p in (F(1,2),F(9,10)):
            rate=sum((p if a else 1-p)*(p if b else 1-p)
                     for a,b in ((0,0),(0,1),(1,0),(1,1)) if 2*a+b>=quota)
            need(rate==(p if quota==2 else p*p),"shared source mass")
            by_class.append(rate)
        x,y=by_class
        cases.append(dict(quota=quota,pass_bad=str(x),pass_good=str(y),bad_given_pass=share(8*x,10*y)))
    # For 1% bad fraction among approved, require b/g <= 5/396 at the hypothetical base rate 8:10.
    target=F(1,100)
    ratio=target*10/((1-target)*8)
    need(F(1,9)**2<=ratio<F(1,9),"conditional ratio example")
    return dict(two_shared_one_independent=cases,ratio_for_one_percent=str(ratio),
        two_conditional_10_90_bounds=share(8*F(1,10)**2,10*F(9,10)**2),
        class_heterogeneity=dict(marginal="1/2",product_of_marginals="1/8",joint_shared_context="1/2"))
