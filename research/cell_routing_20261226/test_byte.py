import math
import unittest

import numpy as np

from byte_prior import FLOOR,local,advance,SUPPORT,MASS,TOTAL,evaluate
from confirm_panel import key


class StructuredBytes(unittest.TestCase):
    def test_utf8(self):
        examples = ("é","ß","郑","ū","\u0800","\ud7ff","\ue000","\U00010000","\U0010ffff")
        for c in examples:
            kind = left = 0
            for x in c.encode():
                self.assertIn(x,SUPPORT[kind])
                kind,left = advance(kind,left,x)
            self.assertEqual((kind,left),(0,0))
        self.assertEqual(advance(4,3,0x20),(0,0))
        self.assertEqual(advance(3,2,0xf4),(5,3))
        self.assertEqual(advance(5,3,0xff),(0,0))

    def test_probability(self):
        for prefix in (b"a",b"aa b",b"\x80",b"\xc2",b"\xe0",b"\xed",b"\xf0",b"\xf4",
                       b"\xf4\x8f",b"\xe0\xa0","Δ言".encode(),bytes(range(256))):
            mass = [list(local([prefix+bytes([x])]))[-1] for x in range(256)]
            self.assertAlmostEqual(math.fsum(mass),1.,14)
            self.assertGreaterEqual(min(mass),FLOOR/256)
        self.assertAlmostEqual(next(local([b"aa"])),
                FLOOR/256+(1-FLOOR)*(MASS[0][97]+1)/(TOTAL[0]+1),15)
        self.assertEqual(list(local([b"\xe0\x80"])),[FLOOR/256])
        self.assertEqual(list(local([b"\xed\xa0"])),[FLOOR/256])
        self.assertEqual(list(local([b"\xf4\x90"])),[FLOOR/256])

    def test_request_reset(self):
        p = np.random.default_rng(28).uniform(.0001,.9,(63,7))
        docs = [bytes(range(32)),bytes(range(33))]
        w = np.random.default_rng(33).dirichlet(np.ones(7),size=5)
        cost,a,r = evaluate(docs,np.array([31,32]),p,w)
        for i,(x,y) in enumerate(((0,31),(31,63))):
            q,b,t = evaluate(docs[i:i+1],np.array([y-x]),p[x:y],w)
            np.testing.assert_allclose(a[x:y],b,rtol=1.e-13)
            np.testing.assert_allclose(cost[i],q[0],rtol=1.e-13)
        self.assertLessEqual(r[1],math.log(9)+1.e-9)

    def test_no_lookahead(self):
        rng = np.random.default_rng(225)
        p = rng.dirichlet(np.ones(256),size=(7,7))
        w = rng.dirichlet(np.ones(7),size=5)
        for prefix in ("cat","ä".encode()[:1],"年".encode()[:2]):
            if isinstance(prefix,str):
                prefix = prefix.encode()
            n = len(prefix)
            outputs = []
            for c in range(256):
                doc = prefix+bytes([c])
                mat = np.stack([p[i,:,x] for i,x in enumerate(doc[1:])])
                _,q,_ = evaluate([doc],np.array([n]),mat,w)
                outputs.append(q[-1])
            self.assertAlmostEqual(math.fsum(outputs),1.,13)

    def test_id_order(self):
        self.assertEqual(sorted(range(51),key=key),sorted(reversed(range(51)),key=key))
        self.assertEqual(len(set(map(key,range(51)))),51)


if __name__=="__main__":
    unittest.main()
