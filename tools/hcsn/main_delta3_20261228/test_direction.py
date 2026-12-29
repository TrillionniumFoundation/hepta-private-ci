"""CPU regression around a smooth path, including a change of sign."""
import json
import math
import unittest
import numpy as np
from .scan_audit import DATA, experiment
from .curvature import F, Q, endpoint, verdict, bounded_exp, path


class Directions(unittest.TestCase):
    def test_resumed(self):
        for n in (1,2,17,47,181):
            row=experiment(n)
            self.assertLess(max(row['tree']+row['resumed']),1e-12)
            if n>=13:
                self.assertEqual(row['detached_peak'][0],0.)

    def test_opposite_sign(self):
        # Constant displacement, nonconstant targets: convex minimum in (0,1).
        row=verdict([F(2,5)]*2,[F(9,10)]*2,[0,1])
        self.assertTrue(row['interior_turn'])
        self.assertEqual([row[k] for k in ('slope','direction','monotone')],[-1,1,0])

    def test_flat(self):
        row=verdict([F(1,8)],[F(1,8)],[1])
        self.assertEqual(row['direction'],0)
        self.assertFalse(row['adopted'])
        self.assertFalse(row['certified'])
        with self.assertRaises(ValueError):
            bounded_exp(F(5,2))

    def test_reference(self):
        p=[F(1,2),F(1,3),F(1,4),F(1,7)]
        d=[F(1,5),F(-1,4),F(1,6),F(-1,11)]
        y=[0,1,1,0]
        v,g,h,*_=endpoint(p,y,d)
        def root(t):
            return math.log(sum(math.exp(2*(a+t*b-u)**2) for a,b,u in zip(p,d,y))/4)/2
        t=.0001
        self.assertAlmostEqual(float(v.lo),root(0),14)
        self.assertAlmostEqual(float(g.lo),(root(t)-root(-t))/(2*t),8)
        self.assertAlmostEqual(float(h.lo),(root(t)-2*root(0)+root(-t))/t**2,6)

    def test_wrong_history(self):
        parent=np.zeros(1025,dtype='<f4')
        parent[-1]=.5
        child=parent.copy()
        child[-1]=.25
        row=dict(parent=[0]*8+[Q//2],candidate_q24=Q//4,h=[0]*1024)
        self.assertEqual(path(parent,child,[row])['deviation'],0)
        with self.assertRaises(ValueError):
            path(parent,child,[dict(row,candidate_q24=1)])

    def test_receipts(self):
        rows=json.loads((DATA/'CURVES.json').read_bytes())['results']
        self.assertEqual(sum(z['adopted'] for z in rows),3)
        switches=[]
        for r in rows:
            a,b=r['qualification'],r['subsequent']
            if a['direction']!=b['direction']:
                switches.append(r['repo'])
            for p in (a,b):
                self.assertEqual(p['certified'],p['direction'])
                self.assertEqual(p['monotone'],p['direction'])
                self.assertLessEqual(p['physical']['deviation'],p['physical']['bound'])
        self.assertEqual(switches,['facebook/react','redis/redis'])
