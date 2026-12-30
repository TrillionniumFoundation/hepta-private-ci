from film_probe import *

N=49
PAIRS=list(combinations(range(N),2))
WIDTH=len(PAIRS);FULL=(1<<WIDTH)-1
OFF=[next((k for k,(u,v) in enumerate(PAIRS) if u==j),WIDTH) for j in range(N)]

def within(items):
    mask=0
    for i in bits(items):
        mask|=(items>>(i+1))<<OFF[i]
    return mask

def masks(g,words,i,answers):
    classes=defaultdict(int)
    for p,ans in enumerate(answers):
        classes[ans]|=1<<p
    diff=FULL^sum(within(group) for group in classes.values())
    zero=classes.get(frozenset(),0)
    nonempty=((1<<N)-1)^zero
    common=within(nonempty)
    available=sum(1<<p for p,w in enumerate(words) if w[0] in g[i])
    return {'all':diff,'active':diff&within(available),'positive':diff&common}

def family(table):
    ordered=sorted(table,key=lambda x:-x.bit_count())
    maximal=[];union=0
    for m in ordered:
        if any((m&y)==m for y in maximal):continue
        maximal.append(m);union|=m
    return maximal,union
