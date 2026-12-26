from random import Random
from unittest import TestCase

from . import policy as p

np,m,l = p.np,p.m,p.l


class Choices(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = p.c.library()
        cls.dll,_ = cls.library.__enter__()
        cls.line = p.c.shape(cls.dll,244)
        cls.row,full = p.c.intervals(cls.dll,244,cls.line)
        prices = [p.c.choose(full).price]*m.K
        cls.plan = p.Plan(np.stack([cls.line]*m.K),np.stack([l.steps(244)]*m.K),np.asarray(prices),[cls.row]*m.K)

    @classmethod
    def tearDownClass(cls):
        cls.library.__exit__(None,None,None)

    def test_order(self):
        self.assertEqual(p.closest(14*l.k.SCALE//256),m.x.RATES.index(240))
        self.assertEqual(p.closest(0),m.K-1)
        self.assertEqual(p.closest(l.k.SCALE),0)
        self.assertRaises(ArithmeticError,p.closest,l.k.SCALE+1)

    def test_first(self):
        rng = Random(23)
        samples = np.array(rng.choices(range(5),weights=(30,10,10,3,2),k=l.PERIODS*m.P)).reshape(m.P,-1)
        arms = np.full(m.P,m.ANCHOR,dtype=np.int32)
        prices = self.plan.price[arms]
        first,bits = p.decisions(self.plan,arms,prices,samples)
        self.assertTrue(first.max()>0)
        step = list(map(int,l.steps(244)))
        for who,row in enumerate(samples):
            total = hit = 0
            for pos,code in enumerate(row,1):
                total += step[code]
                above = total>=int(prices[who])-int(self.line[m.N-pos])
                self.assertEqual(above,bits[who,pos-1])
                if above and not hit:
                    hit=pos
            self.assertEqual(hit,first[who])
        # Change every later code, including other users' entire suffixes.
        for cut in (1,32,55,123,400,511):
            altered = np.full_like(samples,4)
            altered[0,:cut] = samples[0,:cut]
            _,alternate = p.decisions(self.plan,arms,prices,altered)
            self.assertTrue((bits[0,:cut]==alternate[0,:cut]).all())

    def test_terminal(self):
        a = np.zeros((m.P,m.N),dtype=np.int32)
        with l.k.library() as (fn,info):
            limits,chosen,_ = p.prefix(fn,a[:,:m.B])
        source = p.apply(self.plan,limits,chosen,a)
        a[:,-1] = 4
        self.assertEqual(source,p.apply(self.plan,limits,chosen,a))
        self.assertTrue(all(m.B<v<m.N for block in source.values() for v in block["first"]))

    def test_upper(self):
        h = [p.c.bound((32-j,0,0,0,j)) for j in range(33)]
        summary = p.coverage(self.row,np.asarray([v*l.RISK//1 for v in h],dtype=np.uint64))
        options = [p.c.choose(self.row,v) for v in h]
        self.assertEqual(sum(not v.record()["minimal"] for v in options),summary["ambiguous"])
        self.assertEqual(sum(v.upper==0 for v in options),summary["never"])
