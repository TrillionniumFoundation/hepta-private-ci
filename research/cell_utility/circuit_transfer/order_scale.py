"""Enumerate or sample finite partial orders. All graph rows are integer bit sets."""
from functools import lru_cache


def ensure(p):
    if not p:
        raise ValueError("precedence invariant")


def bits(s):
    while s:
        b = s&-s
        yield b.bit_length()-1
        s ^= b


def transpose(graph):
    pred = [0]*len(graph)
    for i,v in enumerate(graph):
        for j in bits(v):
            pred[j] |= 1<<i
    return tuple(pred)


def close(graph):
    r = list(graph)
    for j,x in enumerate(r):
        b = 1<<j
        for i,row in enumerate(r):
            if row&b:
                r[i] |= x
    return tuple(r)


def check(w):
    ensure(all(not (v>>i)&1 for i,v in enumerate(w)) and w==close(w))


def all_orders(n):
    if not n:
        yield ()
        return
    b = 1<<(n-1)
    for old in all_orders(n-1):
        # Add the last label with a predecessor ideal and a successor filter.
        up = [s for s in range(b) if all(not (old[i]&~s) for i in bits(s))]
        for excluded in up:
            earlier = (b-1)^excluded
            valid = excluded
            for i in bits(earlier):
                valid &= old[i]
            rows = tuple(row|(b if earlier&(1<<i) else 0) for i,row in enumerate(old))
            for later in up:
                if not later&~valid:
                    yield (*rows,later)


def draw(n,density,rng):
    order = rng.sample(range(n),n)
    a = [0]*n
    for j,x in enumerate(order):
        for y in order[j+1:]:
            if rng.random()<density:
                a[x] |= 1<<y
    return close(a)


def backward(w):
    return tuple(v&((1<<i)-1) for i,v in enumerate(w))


def tournament(r):
    n = len(r)
    pred = transpose(r)
    return tuple(v|(((1<<n)-(2<<i))&~pred[i]) for i,v in enumerate(r))


def edges(graph):
    return sum(v.bit_count() for v in graph)


def legal(order,w):
    left = (1<<len(w))-1
    for i in reversed(order):
        if not left&(1<<i) or w[i]&left:
            return False
        left ^= 1<<i
    return not left


def extension(graph):
    pred = transpose(graph)
    left = (1<<len(graph))-1
    order = []
    while left:
        for i in bits(left):
            if not pred[i]&left:
                order.append(i)
                left ^= 1<<i
                break
        else:
            return None
    return tuple(order)


@lru_cache(maxsize=8192)
def minimum_order(graph):
    pred = transpose(graph)
    @lru_cache(None)
    def solve(subset):
        if not subset:
            return 0,()
        candidates = []
        for i in bits(subset):
            if not pred[i]&subset:
                val,tail = solve(subset^(1<<i))
                smaller = subset&((1<<i)-1)
                candidates.append((val+smaller.bit_count(),(i,*tail)))
        return min(candidates)
    return solve((1<<len(graph))-1)


def targets(order,r):
    # Additional increasing first answers that disagree with this permutation.
    selected = []
    later = 0
    for x in reversed(order):
        for j in bits(later&((1<<x)-1)&~r[x]):
            selected.append((j,x))
        later |= 1<<x
    return selected


def offline(w):
    # Independent minimum calculation, retaining all true precedences.
    return minimum_order(w)[0]-edges(backward(w))


def schedule(w):
    r = backward(w)
    v,order = minimum_order(r)
    instructions = targets(order,r)
    ensure(len(instructions)==v-edges(r))
    ensure(legal(order,w) and all(not w[a]&(1<<b) for a,b in instructions))
    return instructions,order


def nested(n):
    return tuple((1<<(n-i-1)) if i>=n-i else 0 for i in range(n))


def triangles(a,pred):
    for i,row in enumerate(a):
        tail = ~((2<<i)-1)
        for j in bits(row&tail):
            for k in bits(a[j]&pred[i]&tail):
                yield i,j,k


def longer_cycle(a):
    # Shortest path back to its minimum vertex. Used only after all triangles go.
    best = None
    for i in range(len(a)):
        tail = ~((2<<i)-1)
        seen = 1<<i
        paths = [(i,)]
        for path in paths:
            if a[path[-1]]&(1<<i):
                best = min(best,(len(path),path)) if best else (len(path),path)
                break
            for j in bits(a[path[-1]]&tail&~seen):
                seen |= 1<<j
                paths.append((*path,j))
    return best[1] if best else None


def links(path):
    return [tuple(sorted((i,j))) for i,j in zip(path,path[1:]+path[:1])]


def choose(a,asked,method):
    if method=="first":
        reachable = close(a)
        return min(tuple(sorted((i,j))) for i,row in enumerate(a) for j in bits(row)
                   if reachable[j]&(1<<i) and tuple(sorted((i,j))) not in asked)
    triples = triangles(a,transpose(a))
    if method=="popular":
        scores = {}
        for cycle in triples:
            for pair in links(cycle):
                if pair not in asked:
                    scores[pair] = scores.get(pair,0)+1
        if scores:
            return min(scores,key=lambda k:(-scores[k],k))
        path = longer_cycle(a)
    else:
        ensure(method=="short")
        path = next(triples,None) or longer_cycle(a)
    ensure(path is not None)
    return min(k for k in links(path) if k not in asked)


def active(w,method):
    a = list(tournament(backward(w)))
    asked = set()
    while True:
        order = extension(a)
        if order is not None:
            ensure(legal(order,w))
            return len(asked),edges(a)-edges(w)
        pair = choose(a,asked,method)
        ensure(pair not in asked)
        asked.add(pair)
        i,j = pair
        if not (w[i]&(1<<j) or w[j]&(1<<i)):
            a[i] &= ~(1<<j)


def fixed(w):
    n = len(w)
    a = tournament(backward(w))
    if extension(a) is not None:
        return 0
    def test(m):
        trial = []
        for i,row in enumerate(a):
            start = i*(2*n-i-1)//2
            length = min(n-i-1,max(0,m-start))
            block = ((1<<length)-1)<<(i+1)
            trial.append(row&(~block|w[i]))
        return extension(trial) is not None
    low,high = 0,n*(n-1)//2
    while low+1<high:
        mid = (low+high)//2
        if test(mid):
            high = mid
        else:
            low = mid
    ensure(test(high) and not test(low))
    return high
