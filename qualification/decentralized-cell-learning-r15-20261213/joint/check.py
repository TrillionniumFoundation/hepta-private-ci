"""Verify actual four-round failures and compare arbitrary histories with all joint actions."""
from itertools import product
from pathlib import Path
import random
import sys
import tempfile

from kernel import certify
from assign import assign, receive, propose
from policy import History, World
from solver import fit,collect


def exercise(fn):
    rng = random.Random(169)
    for _ in range(1000):
        h = History()
        for _ in range(rng.randrange(12)):
            h.observe(rng.randrange(4),rng.randrange(4))
        allowed = receive(bytes(rng.randrange(1,16) for _ in range(4)),4)
        order = rng.sample(range(4),4)
        def value(picks):
            return len({(h.last[j],a) for j,a in enumerate(picks) if not h.pairs[h.last[j],a]})
        expected = max(map(value,product(*allowed)))
        chosen,_,got = assign(h,allowed,order,'optimal',fn)
        assert got==expected==value([chosen[j] for j in range(4)])
        assert all(a in allowed[j] for j,a in chosen.items())
    for frame in [bytes([0,1,1,1]),bytes([16,1,1,1]),bytes([1,1,1])]:
        try:
            receive(frame,4)
        except ValueError:
            continue
        raise AssertionError('invalid frame accepted')


def diagnose(root,fn):
    world = World(root,'blocks')
    for rep in (652,676,704,716,800):
        turns = list(propose(world,rep,'optimal',fn))[:4]
        m = fit(collect(e for t in turns for j,e,_ in t[0]))
        diff = {k:v.pre-world.env[k].pre for k,v in m.items() if v!=world.env[k]}
        assert diff=={'stack':{('ontable',1)}}


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        fn,details = certify(sys.argv[2],Path(tmp))
        exercise(fn)
        diagnose(sys.argv[1],fn)
        print('ok',details)
