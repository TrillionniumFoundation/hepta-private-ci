"""Exercise synthetic valid and rejected AVC1 panels with both compiled functions."""
from collections import Counter
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from .price import Panel,build,encode,MAX_ROWS,MAX_POS,B


def cases():
    def packet(rows,counts=(3,10,10)):
        return encode(counts,np.array(rows,np.int64))
    r = (2,8,1,17)
    base = packet([r])
    key = (2*B+8)*B+10
    yield "tie",packet([r,r,(2,7,0,17)]),31,(0,(0,key))
    yield "false",packet([r,(2,8,0,18)]),16,(0,(1,key+1))
    yield "hits",packet([(2,7,0,17),r]),16,(0,(1,key))
    yield "exact",packet([(1,10,0,20),r]),16,(101,None)
    yield "complete",packet([(1,9,1,18),r]),16,(0,(1,key))
    yield "cap",packet([(2,10,2,18),r]),16,(0,(1,key))
    yield "none",packet([(2,10,2,18)]),16,(103,None)
    yield "zero_negative",packet([(0,0,0,0)],(1,1,0)),16,(0,(0,1))
    yield "zero_positive",packet([(1,0,0,1)],(1,0,1)),16,(0,(0,B*B+2))
    for row in [(4,8,1,17),(2,11,2,19),(2,8,11,7),(2,8,1,16),
                (2,0,9,1),(0,9,0,19),(3,9,0,19),(2,8,1,4294967295)]:
        yield "bad_last",packet([r,row]),16,(101,None)
    for offset,value in [(0,0),(4,0),(4,MAX_ROWS+1),(8,0),(8,21),(12,MAX_POS),(16,2**32-1)]:
        yield "header",base[:offset]+struct.pack("<I",value)+base[offset+4:],16,(100,None)
    for n in range(len(base)):
        yield "short",base[:n],16,(102,None)
    yield "long",base+b"!",16,(102,None)
    for room in (0,1,8,15):
        yield "room",base,room,(102,None)
    u = MAX_POS
    large = np.tile([u-1,u-1,0,u-1],(MAX_ROWS,1))
    large[-1] = [u,u,0,u]
    yield "limit",encode((u,u,0),large),16,(0,(MAX_ROWS-1,(u*B+u)*B+1))
    large[-1,-1] = 0
    yield "limit_bad",encode((u,u,0),large),16,(101,None)
    rng = np.random.default_rng(7013)
    for _ in range(96):
        rows = []
        # Twelve nonempty episodes. Only aggregate consistency is checked.
        for _ in range(int(rng.integers(1,150))):
            h,f = map(int,rng.integers(0,[13,6]))
            y = h+30-f
            rows.append(((12 if y==42 else min(11,y)),h,f,y))
        candidates = [(a,h,-f,-i) for i,(a,h,f,_) in enumerate(rows) if f<=3]
        target = (103,None)
        if candidates:
            a,h,nf,ni = max(candidates)
            target = (0,(-ni,(a*B+h)*B+31+nf))
        yield "random",packet(rows,(12,12,30)),16,target


def verify(fns):
    counts = Counter()
    for name,wire,room,expected in cases():
        panel = Panel(wire,room)
        for fn in [None,*fns.values()]:
            panel.timed(fn,expected)
        counts[str(expected[0])] += 1
    return dict(counts)


class TestPrice(unittest.TestCase):
    def test_crosscheck(self):
        with TemporaryDirectory() as d:
            fns,_,_ = build(Path(d))
            counts = verify(fns)
            self.assertEqual(set(counts),{"0","100","101","102","103"})
            self.assertGreater(sum(counts.values()),150)
