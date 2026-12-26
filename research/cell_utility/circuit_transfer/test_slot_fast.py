from pathlib import Path
import json
import unittest
import numpy as np

import slot_fast as a


class Pivots(unittest.TestCase):
    def test_active(self):
        rng = np.random.default_rng(685)
        for n in (1,3,12,41):
            for _ in range(4):
                x = rng.standard_normal((n,n+8))
                k = x@x.T
                b = rng.standard_normal(n)
                expected = a.s.sc.reduced(k,b)
                for init in (np.ones(n,bool),np.zeros(n,bool),rng.random(n)<.3):
                    p,steps,fallback = a.restricted(k,b,init)
                    self.assertGreater(steps,0)
                    np.testing.assert_allclose(p,expected,atol=1e-10,rtol=1e-10)
                    self.assertTrue(np.all(p>=0))
                    z = k@p+a.PENALTY*p-b
                    self.assertGreaterEqual(z.min(),-1.e-9)
                    self.assertLess(abs(p@z),1.e-9)

    def test_fallback(self):
        k = np.diag([2.,1.,3.])
        b = np.array([1.,-1.,.5])
        p,n,f = a.restricted(k,b,np.ones(3,bool),limit=0)
        self.assertTrue(f)
        self.assertEqual(n,0)
        np.testing.assert_allclose(p,[1/(2+a.PENALTY),0,.5/(3+a.PENALTY)])

    def test_cuts(self):
        x = np.ones((1,1))
        u = np.array([[1.],[.5],[0.]])
        b = np.array([[-np.inf,1.,1.]])
        w = np.zeros(1,int)
        bag = []
        d,info = a.solve(x,x,u,w,b,witness=bag.append)
        self.assertEqual(info["condition"],"complete")
        self.assertAlmostEqual(d[0,0],.5/(.25+a.PENALTY),12)
        self.assertEqual(bag[0][0,2],0)
        for key,settings in (("iterations",dict(rounds=0)),("capacity",dict(cap=0))):
            _,record = a.solve(x,x,u,w,b,**settings)
            self.assertEqual(record["condition"],key)
            self.assertGreater(record["omitted"],0)

    def test_records(self):
        data = json.loads(Path(__file__).with_name("slot_fast.json").read_bytes())
        self.assertEqual(set(data),{"0","1"})
        for rows in data.values():
            self.assertEqual([r["idx"] for r in rows],list(range(8)))
            for row in rows:
                self.assertEqual(row["condition"],"complete")
                self.assertEqual(row["negative"],0)
                self.assertEqual(row["fallback"],0)
                self.assertLessEqual(row["omitted"],1.e-9)
                self.assertLess(abs(row["relative_gap"]),1.e-10)
