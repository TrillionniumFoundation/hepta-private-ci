import itertools
import json
import os
from random import Random
import unittest
import capacity_flow as f
import capacity_problem as p
import capacity_fit
from diversity_data import HERE


def flows(d,cap,rows):
    def enumerate_row(a):
        n,r = a
        for v in itertools.combinations_with_replacement(r,n):
            yield {k:v.count(k) for k in set(v)}
    for x in itertools.product(*(enumerate_row(a) for a in zip(d,rows))):
        if all(sum(r.get(j,0) for r in x)<=c for j,c in enumerate(cap)):
            yield x


class Flow(unittest.TestCase):
    def test_random(self):
        rng = Random(86291)
        for _ in range(90):
            n,m = rng.randint(1,3),rng.randint(1,3)
            d = [rng.randint(1,3) for _ in range(n)]
            cap = [rng.randint(0,sum(d)) for _ in range(m)]+[sum(d)]
            rows = [{j:rng.randint(-6,6) for j in range(m+1) if j==m or rng.randrange(3)}
                    for _ in range(n)]
            best = max(sum(rows[i][j]*w for i,a in enumerate(x) for j,w in a.items())
                       for x in flows(d,cap,rows))
            self.assertEqual(best,f.solve(d,cap,rows)[0])

    def test_failures(self):
        m = [2,1],[1,3],[{0:5,1:4},{0:7,1:-7}]
        val,x,v = f.solve(*m)
        self.assertEqual((val,x),(15,[{1:2},{0:1}]))
        self.assertRaises(ValueError,f.certify,*m,x,[0,0])
        self.assertRaises(ValueError,f.certify,*m,[{0:2},{0:1}],v)
        self.assertRaises(ValueError,f.certify,*m,[{1:2},{0:True}],v)
        self.assertRaises(ValueError,f.solve,[2],[1],[{0:1}])

    def test_all_thresholds_and_tables(self):
        rng = Random(41612)
        for case in range(9):
            d,cap = [2,1],[1,2,3]
            reward = [[[rng.randint(-250,199) for _ in range(4)] for j in (0,1)]+[[0]*4]
                      for i in (0,1)]
            def rows(t):
                return [{j:sum(r-5*max(-r-t,0)-2-2*(j!=2) for r in z)
                         for j,z in enumerate(row)} for row in reward]
            def eval_at(t):
                v,x,w = f.solve(d,cap,rows(t))
                return 4*v-12*t,x,w
            (score,selected,take),bound = p.refine(eval_at,12)
            self.assertEqual(score,max(4*sum(a[i][j]*w for i,h in enumerate(x) for j,w in h.items())-12*t
                                       for t in range(-199,251) for a in (rows(t),)
                                       for x in flows(d,cap,a)))
            self.assertEqual(score,eval_at(selected)[0])
            self.assertLessEqual(len(bound),450)

    def test_atoms(self):
        h = {-250:3,-1:2,0:1,199:5}
        a = p.Atom(h)
        for t in range(-199,251):
            self.assertEqual(a.value(t,True),sum(w*(r-4-5*max(-r-t,0)) for r,w in h.items()))

    @unittest.skipUnless(os.getenv("MATRIX"),"public aligned responses")
    def test_rebuild(self):
        self.assertEqual(json.loads(json.dumps(capacity_fit.run(os.environ["MATRIX"]))),
                         json.loads((HERE/"capacity_lock.json").read_bytes()))
