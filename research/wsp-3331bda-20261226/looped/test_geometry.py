import unittest
from geometry import *
from geometry_train import loss_grad,anchor_grad

class Maze(unittest.TestCase):
    def test_verifier(self):
        q='S       G'
        self.assertEqual(verify(q,'S  o  ooG',3),((True,True,True),4))
        self.assertEqual(verify(q,'Soo  o  G',3)[0],(True,True,False))
        self.assertFalse(verify(q,'S  oo ooG',3)[0][0])
    def test_analytic_gradient(self):
        rng=np.random.default_rng(1773)
        t=rng.normal(size=(2,30))
        g=loss_grad(t)[1]
        q=t[0].copy()
        v=anchor_grad(q)
        fn=lambda x:.5*((np.diff(x)-1)**2).sum()+.5*x[14]**2
        for _ in range(25):
            d=rng.normal(size=t.shape)
            a,b=loss_grad(t+1e-6*d)[0],loss_grad(t-1e-6*d)[0]
            self.assertAlmostEqual((a-b)/2e-6,float((d*g).sum()),places=5)
            self.assertAlmostEqual((fn(q+d[0]*1e-6)-fn(q-d[0]*1e-6))/2e-6,float(d[0]@v),places=6)
    def test_bf16(self):
        t=np.arange(30,dtype=float)
        self.assertFalse(np.array_equal(t*t,rounded(t*t,'bf16')))
        x=t-14
        self.assertTrue(np.array_equal(x*x,rounded(x*x,'bf16')))
        for d in (-1,0,1):
            keys=2*(x[:,None]+d)*x-x*x
            self.assertTrue((keys.argmax(1)==(t+d).clip(0,29)).all())
            self.assertTrue((np.diff(np.sort(keys)[:,-2:])>=1).all())
    def test_upstream(self):
        for k,n in [('mazetest',1000),('mazefull',8)]:
            r=json.loads((HERE/(k+'.json')).read_bytes())
            self.assertEqual(r['source'],digest((HERE/'benchmark.py').read_bytes()))
            self.assertEqual(r['commit'],PINS['commit'])
            self.assertEqual(r['csv'],DATA[r['split']])
            self.assertTrue(all(x==n for x in r['counts'].values()))
            self.assertTrue(all(c['same'] for c in r['comparisons']))
    def test_summary(self):
        records=json.loads((HERE/'results.json').read_bytes())
        ref=json.loads((HERE/'mazetest.json').read_bytes())['output']
        for split,table in records.items():
            for mode,v in table.items():
                self.assertEqual(v['source'],digest((HERE/'geometry.py').read_bytes()))
                c=v['counts']
                self.assertEqual(c['n'],sum(v['shortest_flags'].count(i) for i in '01'))
                self.assertEqual(c['shortest'],v['shortest_flags'].count('1'))
                self.assertEqual(v['split'],split)
                self.assertEqual(v['mode'],mode)
                for h in v['heads']:
                    self.assertEqual(h['unique_correct']+h['tied_target']+h['wrong'],900)
        for mode in ['original','shift','adam_structure']:
            self.assertEqual(records['test'][mode]['output'],ref)
        self.assertEqual(records['test']['shift']['changed_vs_bf16'],118)
        self.assertEqual(records['train']['original']['counts']['twice'],24)
        self.assertEqual(records['test']['bf16']['counts']['shortest'],0)
        g=json.loads((HERE/'gradient.json').read_bytes())
        self.assertEqual(g['script'],digest((HERE/'geometry_train.py').read_bytes()))
if __name__=='__main__':
    unittest.main()
