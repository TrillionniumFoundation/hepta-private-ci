"""Exact private upper bound and one-history shared lower bound for shuffled quotas."""
from fractions import Fraction as F
from itertools import product
from math import comb,lcm


def check(flag):
    if not flag:
        raise AssertionError("quota integration failed")


def scale(margins):
    common=lcm(*margins)
    return [common//d for d in margins],common


def profiles(data):
    cases=data["endpoints"]
    check([(r["service"],r["variant"]) for r in cases]==
          [("equipment",0),("equipment",1),("library",0),("library",1)])
    factors,total=scale([r["mass"] for r in cases])
    side=[[[v*a for v in row] for row in item["records"]["012"]["by_class"]]
          for item,a in zip(cases,factors,strict=True)]
    return [[[v[c][k] for v in side] for k in range(8)] for c in range(4)],total


def undominated(rows):
    keep=[]
    for i,v in enumerate(rows):
        if not any(all(x>=y for x,y in zip(w,v,strict=True)) and (w!=v or j<i)
                   for j,w in enumerate(rows)):
            keep.append(i)
    return keep


def maximum(table,indices):
    return sum(max(sum(row[i] for i in indices) for row in paths) for paths in table)


def prices(people,table,total):
    # Given one device's past labels, the other devices still have the unconditional mixture.
    # Scale by 4*people to keep every endpoint component integral.
    cost=[[[4*x+(people-1)*sum(p) for x in p] for p in group] for group in table]
    return cost,4*people*total


def difference(v,w):
    return [x-y for x,y in zip(v,w,strict=True)]


def prefixes(base,extra):
    # Integrate one omitted count with all possible split points. If the omitted coefficient
    # is the same on two axes, combine them using Vandermonde before this step.
    prefix=[]
    for n in range(len(base)-extra):
        a=[0]
        b=[0]
        for y in range(extra+1):
            value=comb(extra,y)*base[n+y]
            a.append(a[-1]+value)
            b.append(b[-1]+y*value)
        prefix.append((a,b))
    return prefix


def gain_two(quota,base,binom,row):
    check(row[1]==row[3]<=0)
    prefix=prefixes(base,2*quota)
    rate=-row[1]
    out=0
    for x,z in product(range(quota+1),repeat=2):
        raw=x*row[0]+z*row[2]
        if raw>0:
            a,b=prefix[x+z]
            cut=2*quota+1 if not rate else min(2*quota+1,(raw+rate-1)//rate)
            out+=binom[x]*binom[z]*(raw*a[cut]-rate*b[cut])
    return out


def gain_three(quota,base,binom,first,second):
    u,v=-first[1],-second[1]
    check(v>u>=0)
    prefix=prefixes(base,quota)
    stop=quota+1
    out=0
    for x,z in product(range(stop),repeat=2):
        a0=x*first[0]+z*first[2]
        b0=x*second[0]+z*second[2]
        coeff=binom[x]*binom[z]
        for w in range(stop):
            a=a0+w*first[3]
            b=b0+w*second[3]
            if a<=0 and b<=0:
                continue
            s,t=prefix[x+z+w]
            # Compare 0, a-u*y and b-v*y. First price a-u*y when it is positive.
            cut=0 if a<=0 else (stop if not u else min(stop,(a+u-1)//u))
            acc=a*s[cut]-u*t[cut]
            # On the first interval, b can win only by beating a. On the second it beats zero.
            if b>a and cut:
                j=min(cut,(b-a+v-u-1)//(v-u))
                acc+=(b-a)*s[j]-(v-u)*t[j]
            if b>v*cut:
                j=min(stop,(b+v-1)//v)
                acc+=b*(s[j]-s[cut])-v*(t[j]-t[cut])
            out+=coeff*binom[w]*acc
    return out


def shuffled(quota,table,total,people):
    cost,mass=prices(people,table,total)
    check([undominated(paths) for paths in table]==[[0,1,3],[1],[0,1],[1]])
    check(all(sum(paths[1])==max(map(sum,paths)) for paths in cost))
    n=4*quota
    factor,denominator=scale([i*comb(n,i) for i in range(1,n+1)])
    base=[0,*factor]
    binom=[comb(quota,i) for i in range(quota+1)]
    one=gain_three(quota,base,binom,difference(cost[0][3],cost[0][1]),difference(cost[0][0],cost[0][1]))
    two=gain_two(quota,base,binom,difference(cost[2][0],cost[2][1]))
    floor=F(maximum(cost,range(4)),4*mass)
    change=F(one+two,n*denominator*mass)
    return floor+change,dict(static=str(floor),first=str(F(one,n*denominator*mass)),
                             third=str(F(two,n*denominator*mass)),denominator_bits=denominator.bit_length())


def direct(quota,table,total,people):
    n=4*quota
    mass=F(0)
    value=F(0)
    for point in product(range(quota+1),repeat=4):
        remaining=sum(point)
        if not remaining:
            continue
        part=F(1,n*comb(n,remaining))
        for v in point:
            part*=comb(quota,v)
        mass+=part
        counts=[F(v,remaining) for v in point]
        theta=[(v+F(people-1,4))/people for v in counts]
        for paths in table:
            value+=part*max(sum(q*x for q,x in zip(theta,row,strict=True)) for row in paths)
    check(mass==1)
    return value/total
