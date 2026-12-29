"""Pure visible-history formula and physical F32 writer. No simulator dependency."""
from hashlib import sha256
from io import BytesIO
import math
import sys

import numpy as np

WIDTH = 1024
SHAPE = (2,4,WIDTH)
LENGTH = 4*(2*4*WIDTH+2)
BASE = "bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae"


def need(test,why):
    if not test:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def pack(heads,coefficients):
    need(heads.shape==SHAPE and coefficients.shape==(2,) and
         np.isfinite(heads).all() and np.all((coefficients>=0)&(coefficients<=1)),
         "invalid physical child")
    return heads.astype("<f4").tobytes()+coefficients.astype("<f4").tobytes()


def unpack(blob):
    need(len(blob)==LENGTH,"physical checkpoint length")
    x = np.frombuffer(blob,dtype="<f4")
    w,c = x[:-2].reshape(SHAPE),x[-2:]
    need(pack(w,c)==blob,"noncanonical checkpoint")
    return w,c


def read(path,identity):
    raw = path.read_bytes()
    need(digest(raw)==identity,"lineage mismatch")
    return unpack(raw)


def agreement(actions,hits):
    """Each observation is paired with the preceding observation of that lane."""
    need(actions.ndim==2 and actions.dtype==np.int8 and hits.shape==actions.shape
         and hits.dtype==np.int8 and actions.size>0 and np.all((actions>=0)&(actions<=4))
         and np.isin(hits,[0,1]).all() and not np.any((actions==0)&(hits!=0)),"feedback")
    active = equal = pairs = 0
    for choices,rewards in zip(actions,hits,strict=True):
        previous = {}
        for lane,bit in zip(choices,rewards,strict=True):
            if lane==0:
                continue
            active += 1
            if lane in previous:
                pairs += 1
                equal += int(previous[lane]==bit)
            previous[lane] = bit
    return active,equal,pairs


def target(actions,hits):
    active,equal,pairs = agreement(actions,hits)
    # Symmetric smoothing, capped leverage. Outcomes enter only as within-lane coincidences.
    rho = max(-.5,min(.5,(2*equal-pairs)/(pairs+8)))
    observed = (active+1)/(4*actions.size+4)
    def inverse_exposure(clock):
        missing = .05+.95/(1+math.exp(4)*(1-clock)/(clock-.05))
        return min(2.,1.+(1-observed)*math.expm1(-.75*missing)/
                   (observed*math.expm1(-.75*clock)))
    return np.array([.25*(1-rho)*inverse_exposure(.91),
                     .25*(1+rho)*inverse_exposure(.135)])


def propose(parent,basis,actions,hits):
    w,old = unpack(parent)
    need(basis.shape==SHAPE and basis.dtype==np.float32 and np.isfinite(basis).all(),"basis")
    if not np.any(actions):
        agreement(actions,hits)
        return parent
    updated = ((old.astype(float)+target(actions,hits))*.5).astype("<f4")
    fast,slow = updated.astype(float)-old
    mem,learn = basis.astype(float)
    # Both roles share this rank-at-most-four correction before rounding.
    delta = fast*learn+(fast+slow)*mem
    return pack(w.astype(float)+delta[None],updated)


def main():
    with np.load(BytesIO(sys.stdin.buffer.read()),allow_pickle=False) as d:
        need(set(d.files)=={"parent","basis","actions","hits"},"input interface")
        child = propose(d["parent"].tobytes(),d["basis"],d["actions"],d["hits"])
    sys.stdout.buffer.write(child)


if __name__=="__main__":
    main()
