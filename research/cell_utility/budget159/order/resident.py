"""An isolated copy-on-write E6 head. Immutable original arrays are never replaced."""
from copy import copy
from fractions import Fraction as F
import numpy as np
from ..causal.tree import expand
from ..reproduce import require


def head(actor):
    return np.column_stack((actor.network["w2"][:3],actor.network["b2"][:3])).astype("<f8").tobytes()


def candidate(actor,words):
    require(type(words) is bytes and len(words)==1176,"frame")
    x = np.frombuffer(words,dtype="<f8").reshape(3,49)
    require(np.isfinite(x).all(),"head")
    edited = copy(actor)
    edited.network = actor.network.copy()
    for key,sub in (("w2",x[:,:48]),("b2",x[:,48])):
        y = edited.network[key].copy()
        y[:3] = sub
        y.flags.writeable = False
        edited.network[key] = y
    return edited


def encode(base,delta,radius):
    require(delta.shape==(3,49) and np.isfinite(delta).all() and radius>0,"proposal")
    orig = np.frombuffer(base,dtype="<f8").reshape(3,49)
    new = orig.copy()
    use = delta!=0
    new[use] += delta[use]
    require(np.isfinite(new).all(),"finite head")
    actual = sum((F(float(y))-F(float(x)))**2 for x,y in zip(orig.flat,new.flat))
    require(actual<=F(radius)**2,"budget")
    return new.tobytes()


def fast(ctx,actor,pub,delta,radius):
    before = head(actor)
    words = encode(before,delta,radius)
    local = candidate(actor,words)
    tree,n = expand(ctx,local,pub)
    require(head(local)==words and head(actor)==before,"unmodified base")
    restored = candidate(local,before)
    require(head(restored)==before,"roundtrip")
    return words,tree,n
