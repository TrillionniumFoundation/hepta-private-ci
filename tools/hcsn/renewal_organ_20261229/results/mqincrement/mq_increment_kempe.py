"""Cost-guided exchanges on connected components. Every accepted
move is an exact recoloring. The returned witness gives an upper bound only.
"""
from mq_increment_cp import *
from itertools import combinations

def price(F,cols):
    return sum(sum(bool(g&m) for g in color_masks(cols)) for m in F.slots)

def optimize(F,k,colors,rounds,seed=0):
    r=random.Random(seed)
    masks=[sum(1<<i for i,a in enumerate(colors) if a==c) for c in range(k)]
    edges=F.G
    weights=Counter(g for g in F.slots if F.weight(g)<min(g.bit_count(),k))
    cache={}
    def measure(m):
        if m not in cache:cache[m]=sum(v for g,v in weights.items() if g&m)
        return cache[m]
    def components(y):
        while y:
            layer=y&-y;whole=0
            while layer:
                y^=layer;whole|=layer
                neighbors=0
                for i in b.bits(layer):neighbors|=edges[i]
                layer=y&neighbors
            yield whole
    def candidates(a,v):
        # Flip single components, or several to eliminate one payment.
        z=a|v
        parts=tuple(components(z))
        yielded=set()
        if len(parts)==1:return
        for m in parts:
            yield m;yielded.add(m)
        for key in weights:
            if not (key&a and key&v):continue
            swap=0
            for p in parts:
                if key&p&a:
                    if key&p&v:break
                    swap|=p
            else:
                if swap not in yielded and (z^swap) not in yielded:
                    yield swap;yielded.add(swap)
    pairs=list(combinations(range(k),2))
    cost=sum(map(measure,masks));best=cost;winner=masks.copy()
    trace=[]
    for epoch in range(rounds):
        r.shuffle(pairs)
        for i,j in pairs:
            a=masks[i];v=masks[j]
            minimum=measure(a)+measure(v)
            flip=0;ties=1;now=minimum
            for m in candidates(a,v):
                diff=measure(a^m)+measure(v^m)
                if diff<minimum:minimum=diff;flip=m;ties=1
                elif diff==minimum:
                    ties+=1
                    if r.randrange(ties)==0:flip=m
            if flip:
                cost+=minimum-now
                masks[i]^=flip;masks[j]^=flip
                if cost<best:best=cost;winner=masks.copy();trace.append((epoch,best))
        if epoch%7==6:
            if epoch%28==27:masks=winner.copy()
            for a,v in r.sample(pairs,4):
                parts=list(components(masks[a]|masks[v]))
                m=r.choice(parts);masks[a]^=m;masks[v]^=m
            cost=sum(map(measure,masks))
        if len(cache)>100000:cache.clear()
    out=[0]*len(colors)
    for c,mask in enumerate(winner):
        for i in b.bits(mask):
            b.check(not edges[i]&mask,'failed exchange');out[i]=c
    return out,trace
