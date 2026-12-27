"""Compare selective exact rechecks with all-score integer reconstruction."""
import sys

import numpy as np

from talk_circuit_run import inputs
from talk_data import need
from talk_dyadic import exact
from talk_fallback import decide
from talk_fit import wire
from talk_native import cover
from talk_words import joint,system


def compare(x,y,source,z,truth):
    g,b,active = system(x,y)
    w = joint(g,b,64)
    table = cover(active)
    top = np.eye(len(active),dtype=np.int64)
    reference,_,_ = exact(z,w,table)
    zint = z.astype(np.int64)
    result = {}
    for bits in (16,20,24):
        q = np.rint(w*(1<<bits)).astype(np.int64)
        raw = zint@q
        stats = []
        for j,selector in enumerate((top,table)):
            out,cost = decide(z,w,q,selector,bits,raw)
            need(np.array_equal(out,reference[j]))
            stats.append(cost)
        result[str(bits)] = stats
    return result


if __name__=="__main__":
    print(wire(compare(*inputs(*sys.argv[1:3]))),end="")
