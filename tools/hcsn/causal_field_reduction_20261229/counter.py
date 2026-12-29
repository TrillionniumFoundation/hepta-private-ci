"""Synthetic finite-difference witnesses independent of reduced-model dimension."""
from fractions import Fraction
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import numpy as np

from realization import HERE, load, digest, PINS
from stem import HEADS
from native import Native


def worst(y,weights,ticks):
    split = np.tensordot(weights,y[:,:ticks],axes=1)
    tick,head,channel = map(int,np.unravel_index(np.argmax(abs(split)),split.shape))
    values = y[:,tick,head,channel].tolist()
    residual = sum(c*Fraction(v) for c,v in zip(weights,values,strict=True))
    bound = abs(residual)/sum(map(abs,weights))
    return dict(tick=tick,head=HEADS[head],channel=channel,values=values,
                weights=weights,numerator=str(bound.numerator),denominator=str(bound.denominator),
                lower_bound=float(bound),exceeds_cent=bound>Fraction(1,100))


def run(name,op):
    m = load(name)
    direction = np.sign(m.matrix(0,0)[0].astype("d")@m.input.astype("d"))
    factors = np.array([0,1,-1,.5,-.5],dtype="f")
    x = np.broadcast_to(factors[:,None,None]*direction[None,None,:],(5,32,32)).astype("f")
    k,_ = m.run(x,native=op)
    y = m.predict(k).astype("d")
    return dict(size=name,unit_direction=direction.astype(int).tolist(),output_sha256=digest(y),
                affine_first=worst(y,[-2,1,1,0,0],1),affine_32=worst(y,[-2,1,1,0,0],32),
                quadratic_first=worst(y,[0,1,-1,-2,2],1),quadratic_32=worst(y,[0,1,-1,-2,2],32))


if __name__=="__main__":
    with TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        records = [run(size,op) for size in PINS]
    print(json.dumps(dict(results=records,native=op.report),sort_keys=True,indent=2,allow_nan=False))
