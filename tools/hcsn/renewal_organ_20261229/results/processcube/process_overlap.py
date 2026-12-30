"""Sharp disagreement bounds given only typed one-model marginals and joint correct overlap."""
from itertools import product

def block(seed,child,h):
    """Marginals over (correct, singleton errors..., errors with >=2 possible values).
    h is simultaneous correctness in this block.
    """
    n=sum(seed)
    assert n==sum(child)
    a,b=seed[0],child[0]
    assert max(0,a+b-n)<=h<=min(a,b)
    both_wrong=n-a-b+h
    flexible_match=sum(min(x,y) for x,y in zip(seed[1:],child[1:],strict=True))
    max_same=min(both_wrong,flexible_match)
    min_same=max([0]+[x+y-(n-h)for x,y in zip(seed[1:-1],child[1:-1],strict=True)])
    assert 0<=min_same<=max_same
    return min_same,max_same

def sharp(groups,H):
    """groups[t] = (seed marginal, candidate marginal), H = global both correct."""
    n,h_total,low,high=0,0,0,0
    min_slopes=[]
    max_slopes=[]
    for seed,child in groups:
        n+=sum(seed)
        a,b=seed[0],child[0]
        lo,hi=max(0,a+b-sum(seed)),min(a,b)
        h_total+=lo
        u,v=block(seed,child,lo)
        low+=u
        high+=v
        for h in range(lo+1,hi+1):
            x,y=block(seed,child,h)
            min_slopes.append(x-u)
            max_slopes.append(y-v)
            assert x-u in (0,1) and y-v in (0,1)
            u,v=x,y
    extra=H-h_total
    assert 0<=extra<=len(min_slopes)
    low+=sum(sorted(min_slopes)[:extra])
    high+=sum(sorted(max_slopes,reverse=True)[:extra])
    return n-H-high,n-H-low

def disagreement(seed,row):
    def groups(d):
        x=d['location']
        return [(d['typed_-_-'],d['typed_-_?'],d['typed_-_@']),
                (d['typed_?_?'],d['typed_?_-'],d['typed_?_@']),
                (x,d['typed_@_-'],d['typed_@_?'],d['typed_@_@']-x)]
    H=seed['post']-row['loss']
    assert H==row['post']-row['gain']
    return sharp(list(zip(groups(seed),groups(row),strict=True)),H)

def exhaustive():
    # Independent reachable sets over 5 literal values: correct 0, two singleton
    # errors 1 and 2, two alternative strings 3 and 4 under a single category.
    def add(a,i):
        b=list(a)
        b[min(i,3)]+=1
        return tuple(b)
    def step(states):
        return {(add(a,i),add(b,j),h+(i==j==0),d+(i!=j))
                for a,b,h,d in states for i,j in product(range(5),repeat=2)}
    def check(entries):
        buckets={}
        for groups,h,d in entries:
            key=(groups,h)
            l,r=buckets.get(key,(d,d))
            buckets[key]=(min(l,d),max(r,d))
        for (groups,h),expected in buckets.items():assert sharp(groups,h)==expected
        return len(buckets)
    z=(0,)*4
    states={(z,z,0,0)}
    counts=[]
    for n in range(1,7):
        states=step(states)
        counts.append(check(((((a,b),),h,d) for a,b,h,d in states)))
        if n==2:small=states
    two=check(((((a,b),(c,e)),h+k,d+j)for a,b,h,d in small for c,e,k,j in small))
    return dict(single_group_counts=counts,two_groups=two)
