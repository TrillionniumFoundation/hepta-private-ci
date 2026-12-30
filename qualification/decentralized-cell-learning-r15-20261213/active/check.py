"""Small independent tests for minimum prefix cost and causal allocation."""
import itertools
from pathlib import Path
import random
import sys

from replay import (METHODS, central, collect, domain, fit, frontier, cases, streams,
                    problem, schedule)


def event(name, flag):
    s = frozenset({('p','x'), ('z','x')} if flag else {('p','x')})
    return (name, ('x',)), s, (s - {('p','x')}) | {('q','x')}


def minimum(logs, exact):
    def signature(limits):
        m = fit(collect(e for s,n in zip(logs,limits,strict=True) for e in s[:n]))
        return m if exact else set(m)
    full = signature(list(map(len,logs)))
    grid = itertools.product(*(range(len(s)+1) for s in logs))
    return min(sum(limits) for limits in grid if signature(limits) == full)


def check():
    toy = [[event('a',1), event('a',0)]]
    assert (frontier(toy,False),frontier(toy,True)) == (1,2)
    rng = random.Random(268)
    for _ in range(32):
        logs = [[event(rng.choice('ab'),rng.randrange(2)) for _ in range(3)] for _ in range(3)]
        for exact in [False,True]:
            assert frontier(logs,exact) == minimum(logs,exact)
    logs = [[event(rng.choice('abcd'),rng.randrange(2)) for _ in range(64)] for _ in range(4)]
    for arm in METHODS:
        expected = schedule(arm,logs,7,'x')
        visited = []

        def teacher(j):
            for (name,_),_,_ in logs[j]:
                visited.append(j)
                yield ('op/'+name,None),None,None
        assert schedule(arm,[teacher(j) for j in range(4)],7,'x') == visited == expected


def counterexample(root):
    paths = cases(root,'ferry')
    env = domain(paths[0][1].parent/'domain.pddl')
    starts = [problem(p) for _,p in paths[:4]]
    logs = streams('ferry',0,starts,env)
    assert frontier(logs,True) == frontier(logs,False) == 10
    for use_pairs in (False,True):
        m = fit(collect(e for _,e in itertools.islice(central('ferry',0,starts,env,use_pairs),16)))
        assert set(m) == set(env)
        assert (('empty-ferry',) in m['sail'].pre) == (not use_pairs)
        assert ('empty-ferry',) not in env['sail'].pre


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check()
    counterexample(Path(sys.argv[1]))
    print('ok')
