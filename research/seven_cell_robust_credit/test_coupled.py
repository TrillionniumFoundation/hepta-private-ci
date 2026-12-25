"""Test delay indexing, sign, feedback and projection independently."""
import json
from itertools import product
import unittest

from coupled import ARMS
from coupled_int import Q, W, exact, feedback, heads, jacobian, nearest, signal, trunc, update
from coupled_stream import consume, warm


class Temporal(unittest.TestCase):
    def test_round(self):
        for value in range(-512,513):
            for scale in (2,5,13,21):
                q=trunc(value,scale)
                self.assertEqual(q,int(value/scale))
                self.assertEqual(nearest(value,scale),
                                 min(range(q-1,q+2),key=lambda k:(abs(k*scale-value),abs(k))))

    def test_preserve(self):
        for v in (-4*Q,0,4*Q):
            for a,b in ((0,0),(128,751),(896,0)):
                self.assertEqual(exact(v,v,v,0,a,b),v)

    def test_constant(self):
        m=(64,128,256,256)
        x=[2*Q]*18
        self.assertEqual(warm(x,m,exact),[0,0])
        self.assertEqual(update(m,[0,0,0,0],12),list(m))

    def test_projection(self):
        for g in product((-3,0,1,4),repeat=4):
            m=update([1,894,7,6],g,128)
            self.assertTrue(min(m)>=0 and max(sum(m[:2]),sum(m[2:]))<=896)

    def test_every_cut(self):
        m=[403,293,99,288]
        seq=[0, Q, -Q, -1, Q//3, 2*Q, 4*Q,-4*Q,Q//48,23,0]
        x=signal(seq,m)
        w=warm(seq,m,exact)
        self.assertEqual(w,heads(seq,x))
        for arm in ARMS[:-1]:
            j=jacobian(seq,m,x,diagonal=(arm=="local"))
            for cut in range(len(seq)+1):
                frame=dict(m=m,w=w,arm=arm,size=len(seq),grad=[0]*4,next=0,settled=[0,0],ticket=[])
                consume(frame,seq[:cut],exact)
                self.assertEqual(frame["settled"],[max(0,cut-h) for h in (1,4)])
                frame=json.loads(json.dumps(frame))
                consume(frame,seq[cut:],exact)
                self.assertEqual(frame["grad"],feedback(seq,x,j,w,arm))
                self.assertEqual(frame["settled"],[10,7])
                self.assertEqual(len(frame["ticket"]),4)

    def test_early_origin_rejected(self):
        frame=dict(m=[100,300,200,500],w=[W,W],arm="full",size=8,grad=[0]*4,
                   next=0,settled=[0,0],ticket=[])
        consume(frame,[Q,1,2,3],exact)
        frame["ticket"][0][0]=1
        with self.assertRaisesRegex(ValueError,"credit origin"):
            consume(frame,[4],exact)


if __name__=="__main__":
    unittest.main()
