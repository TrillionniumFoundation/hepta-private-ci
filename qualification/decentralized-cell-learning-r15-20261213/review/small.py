"""Cross-check arbitrary complete towers against reversible unit-cost search.

Independence: the BFS state is a sorted tuple of bottom-up stacks and an
optional held block. BFS does not use precedence, supports or macro actions.
"""
import itertools
import json
from math import comb, factorial
from proof import actions, graph


def shapes(n, largest):
    if not n:
        yield ()
    for k in range(min(n, largest), 0, -1):
        for tail in shapes(n-k, k):
            yield (k,) + tail


def state(parts):
    pos = 0
    for k in parts:
        yield tuple(range(pos,pos+k))
        pos += k


def adjacent(stacks,held):
    if held is None:
        for i,col in enumerate(stacks):
            rest = list(stacks)
            rest[i] = col[:-1]
            yield tuple(sorted(filter(bool,rest))), col[-1]
    else:
        yield tuple(sorted(stacks + ((held,),))), None
        for i in range(len(stacks)):
            rest = list(stacks)
            rest[i] += (held,)
            yield tuple(sorted(rest)),None


def relation(stacks):
    return {x:y for col in stacks for y,x in zip(col,col[1:])}


def empty_distances(stacks):
    layer = {(stacks,None)}
    seen = set()
    d = 0
    while layer:
        seen.update(layer)
        following = set()
        for s,h in layer:
            if h is None:
                yield relation(s),d
            following.update(adjacent(s,h))
        layer = following - seen
        d += 1


def acyclic(D, nodes):
    while nodes:
        rest = {x for x in nodes if nodes & D[x]}
        if rest == nodes:
            return False
        nodes = rest
    return True


def minimum(D, f, g):
    # Check every optimum at minimum size, including all table vertices in the search.
    forced = {x for x in D if x in D[x]}
    others = set(D) - forced
    for k in range(len(others)+1):
        result = None
        for cut in itertools.combinations(sorted(others),k):
            if acyclic(D, others-set(cut)):
                result = forced.union(cut)
                assert result <= f.keys() & g.keys()
        if result is not None:
            return result
    raise AssertionError('no feedback set')


def examples():
    for k in (2,4):
        f = {i+k:i for i in range(k)}
        g = {i+k:(i+1)%k for i in range(k)}
        D = graph(range(2*k), f, g)
        assert D == {i+k:{(i-1)%k+k} for i in range(k)}
        assert len(minimum(D,f,g)) == 1
        assert len(actions(range(2*k), f,g,set(D),{k})) == 2*(k+1)
    for f,g in (({2:1,1:0},{2:1}),({2:1},{2:1,1:0})):
        D = graph(range(3), f,g)
        assert minimum(D,f,g) == {2}
        assert len(actions(range(3), f,g,set(D),{2})) == 6


def verify(n):
    empty = sum(factorial(n)//factorial(k)*comb(n-1,k-1) for k in range(1,n+1))
    tests = extra = passed = 0
    for shape in shapes(n,n):
        goal = tuple(state(shape))
        g = relation(goal)
        count = 0
        for f,d in empty_distances(goal):
            D = graph(range(n),f,g)
            cut = minimum(D,f,g)
            assert d == 2*(len(D)+len(cut)) == len(actions(range(n),f,g,set(D),cut))
            if any(x not in D[x] for x in cut):
                assert len(shape) > 1
                extra += 1
            count += 1
        assert count == empty
        tests += count
        passed += 1
    return dict(n=n,goals=passed,empty=empty,checked=tests,needs_nonloop=extra)


if __name__ == '__main__':
    examples()
    print(json.dumps([verify(n) for n in range(1,7)],sort_keys=True))
