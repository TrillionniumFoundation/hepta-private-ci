"""Maximal unconditional room for new output under uncertain visible truth."""
import numpy as np
from sure_math import layout, bound, order, settlement, Q, check


def projection(z, v, lo, hi, radius):
    check(z.shape == v.shape and z.ndim == 1 and z.dtype == v.dtype == np.int64 and
          0 <= radius <= hi-lo and -32768<=lo<hi<=32767 and len(z)<=16000 and
          min(z.min(),v.min())>=lo and max(z.max(),v.max())<=hi, "input interval")
    left = np.maximum(lo, v-radius)
    right = np.minimum(hi, v+radius)
    clamp = np.minimum(right,np.maximum(left,z))
    d = z-clamp
    credit = int(d@d)
    def guarantee(y):
        nearest = np.where(y>=z,left,right)
        return int((z-y) @ (z+y-2*nearest))
    check(guarantee(clamp)==credit, "projection")
    nominal = guarantee(v)
    check(nominal <= credit, "credit")
    return clamp,credit,nominal


def protect(code,visible,mask,offers,lo,hi,radius):
    z = code[~mask]
    visible_out,credit,nominal = projection(z,visible,lo,hi,radius)
    x = code[mask]
    selected = {}
    for name,y in offers.items():
        share,due,d = order(x,y,lo,hi,credit)
        check(bound(x,d,lo,hi)==due and due<=credit, "risk")
        if share<Q:
            nxt = settlement(x,y,0,share+1,Q)-x
            check(bound(x,nxt,lo,hi)>credit,"one more")
        selected[name] = (share,due,d)
    return visible_out,credit,nominal,selected
