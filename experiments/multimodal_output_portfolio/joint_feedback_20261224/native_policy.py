"""Exact verified-build binding. No fallback when a requested native kernel fails."""
import ctypes
from itertools import product
from math import exp, fsum, log
from pathlib import Path
import random
import sys

from prepare import bound
from saved import check
from analyze import COST
from count16 import best_local, masses
from sorted_hia import arguments, sorted_workload

ELF = "9e0d0a704a1b39d95b2750944150f59993982fbf0d1a9227186e0d43c3ca457f"
SCALE = 1 << 30


class Allocator:
    def __init__(self, path):
        path = Path(path).resolve()
        bound(path.read_bytes(), ELF)
        self.lib = ctypes.CDLL(str(path))
        self.draw = self.lib.sample
        self.draw.restype = ctypes.c_uint32
        self.draw.argtypes = [ctypes.c_uint32]*6
        bound(path.read_bytes(), ELF)
        self.calls = 0

    def allocation(self, costs):
        x = arguments(costs,0)[:5]
        law = [0]*5
        for rank in range(16):
            a = self.draw(*x,rank)
            check(a<5, "invalid action")
            law[a] += 1
        self.calls += 16
        check(tuple(law)==best_local(costs), "native integer minimizer")
        return tuple(law)

    def solve(self, gross, tilt=1.):
        check(len(gross)==73 and tilt>0, "shape or risk")
        value = [exp(tilt*(c-v)) for c,v in zip(COST,gross)]
        policy, flips, maximum = [None]*9, 0, 0.
        for i in reversed(range(9)):
            z = [(value[8*i+j]+value[8*i+j+1])/2 for j in (1,3,5,7)]+[value[i]]
            q = [round(a*SCALE) for a in z]
            policy[i] = self.allocation(q)
            exact = best_local(z)
            flips += int(policy[i]!=exact)
            loss = fsum((a-b)*c for a,b,c in zip(policy[i],exact,z))/16
            check(-1e-14<=loss<=1/SCALE+1e-14,"local loss")
            maximum = max(maximum,loss)
            value[i] = fsum(p*c for p,c in zip(policy[i],z))/16
        return -log(value[0])/tilt,masses(policy),flips,maximum


def test(path):
    s = Allocator(path)
    for case in sorted_workload()["cases"]:
        check(s.draw(*case["arguments"])==case["expected"]["values"][0], "workload")
    rng = random.Random(20261224)
    count = 0
    for z in list(product(range(5),repeat=5))+[tuple(rng.getrandbits(32) for _ in range(5))
                                            for _ in range(4096)]:
        s.allocation(z)
        check(s.draw(*arguments(z,0xffffffff))==13, "invalid rank")
        count += 1
    print(dict(workload=420,draw_calls=s.calls,invalid_checks=count,input_vectors=count,errors=0))


if __name__=="__main__":
    test(sys.argv[1])
