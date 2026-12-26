"""Numerical comparisons for small independent decoder blocks and both full attention geometries."""
from dataclasses import asdict
import sys

import numpy as np

from open_decoder import Engine,Shape,body,distance,mock,reference,require


def checks(lib):
    rng = np.random.default_rng(633)
    out = []
    cases = [
        (Shape(67,4,2,16,129,3,True,1e-6,1000000),(1,2,5,31,32,33,127,129,256,512)),
        (Shape(129,4,1,64,225,2,False,1e-5,100000),(1,4,32,65,175,255)),
        (Shape(1024,16,8,128,3072,1,True,1e-6,1000000),(1,9,40)),
        (Shape(960,15,5,64,2560,1,False,1e-5,100000),(1,17,40)),
    ]
    for s,sizes in cases:
        w = mock(s,rng)
        values = []
        source = rng.normal(0,1,(max(sizes),s.d)).astype(np.float32)
        with Engine(lib,s,w.__getitem__) as engine:
            full = engine.prefill(source)
            for n in sizes:
                a = engine.prefill(source[:n])
                b = reference(s,w.__getitem__,source[:n])
                c = reference(s,w.__getitem__,source[:n],np.float32)
                compare = distance(a,b),distance(c,b),distance(a,full[:n])
                require(max(compare)<3e-5,"prefill accuracy")
                require(np.array_equal(a,engine.prefill(source[:n])),"repeat")
                values.append([n,*compare])
            for bad in (source[:0],np.zeros((513,s.d)),np.zeros((2,s.d+1)),source[:1]*np.nan):
                try:
                    engine.prefill(bad)
                except ValueError:
                    continue
                raise ValueError("bad input accepted")
            altered = source.copy()
            cut = max(sizes)//2
            altered[cut:] *= -1
            require(np.array_equal(full[:cut],engine.prefill(altered)[:cut]),"future dependency")
        try:
            engine.prefill(source[:1])
        except ValueError:
            pass
        else:
            raise ValueError("closed")
        out.append(dict(config=asdict(s),errors=values))
    return out


if __name__=="__main__":
    print(body(checks(sys.argv[1])).decode())
