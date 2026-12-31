"""Exact integer reference for the frozen R128 branch at Q61.

This independent numeric runtime does not replace the B/R confirmation actor.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from pathlib import Path

from tools.hcsn.renewal_belief_20261231.model import RenewalBelief


Q = 1 << 61
MODEL_ID = "000829559df5673eea5eebc0fc482990b0447592533b649b8c321d11180b646a"
ARCHIVE_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"
MAX_CURSOR = (1 << 64)-1
RUNTIME_ID = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
HILBERT_BOUND = Fraction(8129*507904, Q-507904)
L1_BOUND = HILBERT_BOUND/2


@dataclass(frozen=True)
class State:
    model_id: str
    runtime_id: str
    cursor: int
    q: tuple


class FixedPointR128:
    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("frozen branch weights")
        object.__setattr__(self, name, value)

    def __init__(self, archive):
        if type(archive) is not bytes or hashlib.sha256(archive).hexdigest() != ARCHIVE_SHA:
            raise ValueError("the fixed qualified B/R weight archive is required")
        original = RenewalBelief.loads(archive)
        if original.identity != MODEL_ID:
            raise ValueError("frozen B/R content identity required")
        self.original = original
        self.r = tuple(int(Fraction(float(x))*128) for x in original.clock)
        self.e = tuple(tuple(int(Fraction(float(x))*32) for x in row) for row in original.emission)
        if (any(Fraction(float(x)) != Fraction(1,128) for x in original.reset)
                or self.r != tuple(128 >> m for j in range(8) for m in range(8) for sign in range(2))):
            raise ValueError("uniform reset and declared dyadic clocks required")
        for x in range(2):
            for u in range(128):
                if Fraction(float(original.emission[x,u])) != Fraction(self.e[x][u],32):
                    raise ValueError("exact declared emission encoding required")
                j, sign = u//16, 1 if u%2 == 0 else -1
                p = 17+2*j
                if self.e[x][u] != (p if 2*x-1 == sign else 32-p):
                    raise ValueError("fixed reliability and sign order required")
        for u in range(128):
            for v in range(128):
                value = Fraction(self.r[v],16384)
                if u == v:
                    value += 1-Fraction(self.r[v],128)
                if Fraction(float(original.transition[u,v])) != value:
                    raise ValueError("complete stored matrix differs from integer formula")
        self._sealed = True

    def initial(self):
        return State(MODEL_ID,RUNTIME_ID,0,(Q//128,)*128)

    def validate(self, state):
        if (type(state) is not State or state.model_id != MODEL_ID or state.runtime_id != RUNTIME_ID
                or type(state.cursor) is not int or not 0 <= state.cursor <= MAX_CURSOR
                or type(state.q) is not tuple or len(state.q) != 128
                or any(type(x) is not int or not 0 < x < Q for x in state.q)
                or not Q-128 < sum(state.q) <= Q):
            raise ValueError("complete positive Q61 state with matching identities required")
        if state.cursor == 0 and state.q != self.initial().q:
            raise ValueError("canonical initial state required")

    def step(self, observation, state):
        self.validate(state)
        if type(observation) is not int or observation not in (-1,1):
            raise ValueError("integer binary observation required")
        if state.cursor == MAX_CURSOR:
            raise ValueError("u64 observation cursor exhausted")
        if state.cursor == 0:
            predicted = state.q
            scale = 32
        else:
            renewal_mass = sum(r*q for r,q in zip(self.r,state.q))
            predicted = tuple(128*(128-r)*q+renewal_mass for r,q in zip(self.r,state.q))
            scale = 32*16384
        masses = tuple(e*q for e,q in zip(self.e[(observation+1)//2],predicted))
        total = sum(masses)
        if not 0 < total < 1 << 80:
            raise ArithmeticError("proved temporary extent violated")
        next_q = tuple(Q*mass//total for mass in masses)
        result = State(MODEL_ID,RUNTIME_ID,state.cursor+1,next_q)
        self.validate(result)
        return result,Fraction(total,scale*sum(state.q)),dict(
            maximum_numerator_bits=max(x.bit_length() for x in masses),
            denominator_bits=total.bit_length(),sum_q=sum(next_q),minimum_q=min(next_q))


def rational_bounds(bits):
    if type(bits) is not int or not 20 <= bits <= 61:
        raise ValueError("declared grid precision required")
    q = 1 << bits
    h = Fraction(8129*507904,q-507904)
    return dict(bits=bits,eta=Fraction(507904,q),hilbert=h,l1=min(Fraction(2),h/2))
