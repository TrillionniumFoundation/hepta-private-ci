"""A packed transition field for seven typed registers, with a separable action gate."""
from functools import lru_cache
from hia_action import choose
from itertools import product

# Entire row specifies hold, overwrite, clear and a contribution to eligibility.
# Inputs for state are bias, value, admissible source, reset, ambiguous. Last column is an AND.
STATE=("bias","value","trusted","reset","ambiguous")
TESTS=("bound","current_draft","venue","calendar","requirements","consent","execution",
       "unchanged","no_veto","unique","consistent","latest")
KEYS=STATE+TESTS


def program():
    # HOLD wins when the source is untrusted or no value is offered. CLEAR always beats WRITE.
    gates=[[3,0,0,0],[0,2,0,0],[0,2,0,0],[0,0,6,0],[0,0,6,0]]
    return gates+[[0,0,0,1] for _ in TESTS]


def immutable(weights):
    if len(weights)!=len(KEYS) or any(len(r)!=4 for r in weights):
        raise ValueError("layout")
    if any(type(x)!=int or abs(x)>12 for r in weights for x in r):
        raise ValueError("coefficient")
    return tuple(tuple(r) for r in weights)


def checkbits(bits,n):
    if len(bits)!=n or any(type(x)!=int or x not in (0,1) for x in bits):
        raise ValueError("binary event")


@lru_cache(maxsize=256)
def transition(bits,w):
    checkbits(bits,4)
    features=tuple(zip(*w[:len(STATE)]))[:3]
    k,r=choose(features,[1,*bits],1,1)
    if not 0<=k<3:
        raise ValueError("nonunique transition")
    return k


@lru_cache(maxsize=8192)
def release(bits,w):
    checkbits(bits,len(TESTS))
    coeff=[r[3] for r in w[len(STATE):]]
    k,r=choose([list(bits)],coeff,len(TESTS),1)
    return k==0


def verify(w):
    for bits in product(range(2),repeat=4):
        expect=2 if any(bits[2:]) else int(all(bits[:2]))
        if transition(bits,w)!=expect:
            raise ValueError("counterexample to register contract")
    # Ordering all zero/one gate inputs by support suffices for this nonnegative unit row.
    if any(r[3]!=1 or any(r[:3]) for r in w[len(STATE):]):
        raise ValueError("invalid unanimity weights")
    for i in range(len(TESTS)+1):
        bits=tuple(int(j!=i) for j in range(len(TESTS)))
        if release(bits,w)!=all(bits):
            raise ValueError("counterexample to permission contract")
    return w
