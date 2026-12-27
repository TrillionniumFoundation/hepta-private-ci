"""Independent check of simultaneous and distinct first deliveries."""
import unittest
from addition import (HERE,versions,worlds,DEV,baseline,Game,Expanded,retime,M,R,F,
                      overspends,tag,json)
from contingent import channel
from test_contingent import independent,utility


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=worlds.sample(DEV,24,'sample')
        p=cls.p[0]
        cls.root=Game(p,retime(p,baseline(p)[0]))
        cls.g=Expanded(cls.root,False)

    def test_shared_and_distinct(self):
        g=self.g
        self.assertEqual(g.external,{6:2})
        self.assertEqual(len(g.branch),1)
        first=g.base[0].ticks[0]
        self.assertLess(first,6)
        # Three once-only alternatives, one sharing the old first date.
        # Include an unconditional root stop and preserve the old remainder.
        a=[0]*g.K
        a[1]=1
        a[g.J+2]=2
        a[g.J+10]=1
        a[g.J+13]=1
        batch=g.mixture(tuple(a),8)
        v,b=g.box.worst(g.values(tuple(a),8))
        for w,word in enumerate(g.words):
            for k,u in enumerate(g.knots):
                t=F(u,g.unit)
                results=[]
                for flags in range(16):
                    old=independent(g.p,g,word,flags)
                    f=F(g.p['failure_probability'])+(R if flags&4 else -R)
                    p=channel(g.p['reliability'][5])[word[6]][1]+(R if flags&8 else -R)
                    new=[f,(1-f)*(1-p),(1-f)*p]
                    def ev(tree,q):
                        return sum(x*utility(r,t,word[6]) for r,x in zip(tree,q,strict=True))
                    value=-ev(g.base,old)
                    for z,tree in batch:
                        tick=tree[0].ticks
                        q=[F(1)] if not tick else old if tick[0]==first else new
                        value+=z*ev(tree,q)
                    row,den=g.row(g.box,w,k,flags)
                    self.assertEqual(value,F(sum(x*y for x,y in zip(row,a)),den*8))
                    results.append(value)
                self.assertEqual(min(results),results[b[w,k]])
                self.assertEqual(min(results),F(v[w,k],g.unit*g.box.d*8))

    def test_path_and_recovery(self):
        for p in self.p:
            base=Game(p,retime(p,baseline(p)[0]))
            g=Expanded(base,True)
            h=Expanded(base,False)
            self.assertTrue(set(g.table)<=set(h.table))
            self.assertFalse(any(overspends(t,g.base) for t in g.table))
            for t in h.table:
                d,x=h.as_columns(((F(1),t),))
                self.assertEqual(h.mixture(x,d),((F(1),t),))
            for z in (g,h):
                a,b,u,detail=z.solve(z.box)
                self.assertLessEqual(b,u)
                self.assertLess(u-b,F(1,10**7))
                self.assertEqual(b,z.certify(a,M,z.box)[0])

    def test_extra_receipts(self):
        if not (HERE/'expanded_results.json').is_file():
            self.skipTest('pending confirmation')
        def read(name):
            return json.loads((HERE/('expanded_'+name+'.json')).read_text())
        self.assertEqual(read('frozen'),versions())
        self.assertEqual(read('plans')['environment'],tag(read('frozen')))
        self.assertEqual(read('results')['plan'],tag(read('plans')))
        self.assertEqual(read('results')['witness'],tag(read('examples')))
        self.assertEqual(read('timing')['results'],tag(read('results')))
        for name,x in read('results')['panels'].items():
            self.assertLessEqual(x['lower']['box'],x['lower']['path'])
            self.assertLessEqual(x['lower']['path'],x['lower']['free'])
            for key,data in x['scores'].items():
                for k in ('box','path','direct','bp'):
                    self.assertEqual(data[k]['extra_calls']+data[k]['higher_fee'],0)
                    if not key.endswith('invert'):
                        self.assertEqual(data[k]['losses'],0)


if __name__=='__main__':
    unittest.main()
