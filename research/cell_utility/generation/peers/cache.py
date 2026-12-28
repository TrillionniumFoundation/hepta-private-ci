"""Two simultaneous slots must stay resident until the entire question has been served."""
from collections import deque
from .cluster import K,require


def simulation(pairs,sizes,capacity,oracle):
    require(2<=capacity<=len(sizes)==K,"capacity")
    remaining = [deque() for _ in sizes]
    for j,pair in enumerate(pairs):
        require(len(pair)==len(set(pair))==2 and all(0<=x<K for x in pair),"pair")
        for x in pair:
            remaining[x].append(j)
    loaded = {}
    traffic = misses = peak = 0
    for j,pair in enumerate(pairs):
        for k in pair:
            require(remaining[k].popleft()==j,"time")
        for r,k in enumerate(pair):
            if k not in loaded:
                if len(loaded)==capacity:
                    discard = [c for c in loaded if c not in pair]
                    if oracle:
                        drop = max(discard,key=lambda c:remaining[c][0] if remaining[c] else len(pairs))
                    else:
                        drop = min(discard,key=loaded.__getitem__)
                    del loaded[drop]
                misses += 1
                traffic += sizes[k]
            loaded[k] = (j,r)
        require(set(pair)<=loaded.keys() and len(loaded)<=capacity,"cache")
        peak = max(peak,sum(sizes[x] for x in loaded))
    return dict(misses=misses,bytes=traffic,peak=peak)
