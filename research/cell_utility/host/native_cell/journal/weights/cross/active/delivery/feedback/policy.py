"""Declared features and policy updates. No fixture outputs are available here."""
from functools import lru_cache
import struct
from typing import NamedTuple

from ...tree import answer, members, outcomes
from .....codec import HEADER
from ..model import direct
from ..prices import Reuse


class Arm(NamedTuple):
    name: str
    mode: str
    warm: bool
    online: bool


ARMS = (Arm("fixed", "constant", False, False), Arm("vote", "vote", False, True),
        Arm("step", "step", False, True), Arm("prior", "vote", True, False),
        Arm("prior_vote", "vote", True, True), Arm("prior_step", "step", True, True))
WORLDS = outcomes(6)
MASKS = tuple(m for m in range(64) if m.bit_count() == 3)
CUTS = [(m, j) for m in MASKS for j in (1, 2, 3)]
TEST = tuple(x for x in range(64) if 3 <= x.bit_count() <= 5)
MAIN = tuple(sorted(TEST, key=lambda x: (17*x+5) % 64))
ORDERS = dict(main=MAIN, ascending=TEST, descending=TEST[::-1])
UNIVERSE = (1 << len(WORLDS))-1
SUPPORT = tuple(sum(answer(h, x) << i for i, h in enumerate(WORLDS)) for x in range(64))
FEATURES = [tuple(1 if (x & m).bit_count() >= j else -1 for m, j in CUTS)+(1,)
            for x in range(64)]
MATRIX = [8192*((m >> i) & 1) for i in range(6) for m, _ in CUTS]
MATRIX.extend(4096*(1-2*j) for _, j in CUTS)
PREFIX = HEADER.pack(b"HMCELL3\0", 1, 6, 60, 1, 4096, 481)+struct.pack("<420h", *MATRIX)


@lru_cache(maxsize=1)
def questions():
    engine = Reuse(6)
    return engine.tree(7, 1)[1]


def restrict(state, x, feedback):
    group = SUPPORT[x] if feedback else ~SUPPORT[x]
    state &= group
    if not state:
        raise ValueError("contradiction")
    return state


def dot(left, right):
    return sum(a*b for a, b in zip(left, right, strict=True))


class Policy:
    def __init__(self, mode, evidence=()):
        if mode not in ("vote", "step", "constant"):
            raise ValueError("unknown model")
        self.mode = mode
        self.state = UNIVERSE
        self.code = [0]*61
        for x, label in evidence:
            self.update(x, label)

    def update(self, x, label):
        if self.mode == "vote":
            self.state = restrict(self.state, x, label)
        if self.mode == "step":
            z = FEATURES[x]
            residual = 1024*(2*label-1)-dot(self.code, z)
            # ||z||^2 = 61. Odd denominator precludes a half tick tie.
            step = (residual+30)//61
            self.code = [c+step*v for c, v in zip(self.code, z, strict=True)]

    def predict(self, x):
        if self.mode == "vote":
            return int((self.state & SUPPORT[x]).bit_count()*2 > self.state.bit_count())
        return int(dot(self.code, FEATURES[x]) > 0)

    def weights(self):
        if self.mode == "vote":
            tail = [0]*61
            for i in members(self.state):
                mask, votes = direct(WORLDS[i])
                base = 3*MASKS.index(mask)
                for j in range(3):
                    tail[base+j] += 16*(votes[j+1]-votes[j])
                tail[-1] += 16*(votes[0]+votes[-1]-1)
        else:
            tail = [2*v for v in self.code]
        tail[-1] -= 1
        return PREFIX+struct.pack("<61h", *tail)
