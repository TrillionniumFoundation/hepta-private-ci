from fractions import Fraction as F
from itertools import product
import unittest
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_needed_bits.certificate import forced
from ..direct_repeated.study import ranking
from .codec import pack,unpack,size
from .issue import trial


class Tick(unittest.TestCase):
    def test_small(self):
        for n in range(8):
            for states in product((-1,0,1),repeat=n):
                items = [(i,v) for i,v in enumerate(states) if v>=0]
                for batch in (True,False):
                    data = pack(n,items,batch)
                    self.assertEqual(unpack(n,data,batch),items)
                    if batch:
                        self.assertEqual(len(data),1+size(n,len(items)))

    def test_edges(self):
        for k in (0,1,2,23,75,127,151,152):
            for start in (0,152-k):
                items = [(i,i%2) for i in range(start,start+k)]
                for b in (False,True):
                    self.assertEqual(unpack(152,pack(152,items,b),b),items)
        self.assertEqual(pack(152,[(126,1),(127,0),(151,1)],False),bytes([253,254,0,254,49,255]))
        for n,data,b in ((1,b"",False),(2,b"\xfe\xff",False),(1,b"\x00\x00\xff",False),
                         (3,b"\x01\xff",True),(1,b"\x01",True),(152,b"\xfe\x32\xff",False)):
            with self.assertRaises(ValueError):
                unpack(n,data,b)

    def test_all_unknown_patterns(self):
        for rate in ((F(1,2),)*3,(F(1,4),F(1,2),F(7,8))):
            for weights in product((1,2),repeat=3):
                for visible in product((-1,0,1),repeat=3):
                    known = {j:z for j,z in enumerate(visible) if z!=-1}
                    terms = [(j,j,weights[j]) for j in range(3)]
                    possible = set()
                    for status in product((-1,0,1),repeat=3):
                        pre = [known.get(j,z) for j,z in enumerate(status)]
                        scores = [p if v<0 else (p+w*v)/(1+w)
                                  for p,w,v in zip(rate,weights,pre,strict=True)]
                        possible.add(ranking(scores)[0])
                    self.assertEqual(forced(rate,terms,known,1,2),
                                     next(iter(possible)) if len(possible)==1 else None)

    def test_process(self):
        tasks = mock([(0,4),(1,2),(1,2),(3,4)],(1,0,1,1))
        tasks["b"] = mock([(0,0),(2,2),(3,4),(5,7)],(0,0,1,1))["a"]
        dates = calendar(tasks,ZERO)
        for lag in (0,None):
            rows = [trial(mode,dates,tasks,[F(1,2)]*3,lag,2,True)[0] for mode in ("single","fold","group")]
            for k in ("actions","receipts","delivered","subscribed"):
                self.assertEqual(len({v[k] for v in rows}),1)
            self.assertEqual(rows[1]["bundled"],rows[2]["bundled"])


if __name__=="__main__":
    unittest.main()
