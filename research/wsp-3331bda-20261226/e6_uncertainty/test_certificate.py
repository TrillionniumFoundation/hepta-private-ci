"""Receipt integrity, direct E6 rational integration and deletion checks."""
import unittest,json
import cohort as c
import main
from exact import F,S,ZERO,box,argmin_box
from test_exact import counterexample

class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen=json.loads((c.HERE/'seal.json').read_bytes())
        cls.results=json.loads((c.HERE/'results.json').read_bytes())

    def test_chain(self):
        self.assertEqual(self.frozen['inputs'],main.inputs())
        self.assertEqual(self.results['seal'],c.e.sha((c.HERE/'seal.json').read_bytes()))
        self.assertEqual(self.frozen['prior'],c.PRIOR_SHA)
        self.assertEqual(self.frozen['cohort']['n'],384)
        self.assertEqual(self.results['cohort']['n'],768)
        self.assertNotEqual(self.results['cohort']['worlds'],self.frozen['cohort']['worlds'])
        self.assertEqual(set(self.results['groups']),set(c.GROUPS))

    def test_bound_contract(self):
        for k,group in self.frozen['selection'].items():
            self.assertEqual(list(c.GROUPS[k]),group['arms'])
            for method,raw in group['selected'].items():
                weights=list(map(F,raw))
                self.assertEqual(sum(weights),1)
                self.assertGreaterEqual(min(weights),0)
            for method in ['robust','absolute']:
                b=group[method]
                self.assertTrue(b['tol_met'])
                self.assertLessEqual(b['gap_pico'],10000)
                self.assertLessEqual(b['attained'][1],b['bracket'][1])
                self.assertLessEqual(b['nodes'],129)

    def test_signs_and_records(self):
        for k,group in self.results['groups'].items():
            p=group['plans']
            self.assertEqual(p['zero']['gain']['admit'],'equal')
            for rec in p.values():
                for field in ['gain','vs_clean']:
                    proof=rec[field]
                    lo,hi=proof['box']
                    self.assertLessEqual(hi-lo,2)
                    self.assertTrue(lo<=hi)
                    if proof['admit']=='yes':
                        self.assertGreater(lo,0)
                    if proof['admit']=='no':
                        self.assertLess(hi,0)
                    a,b=proof['p_enclosure']
                    self.assertTrue(0<=a<=F(proof['p'])*S<=b<=S)
                self.assertLessEqual(rec['gain']['box'][0]/S,rec['endpoint_gain']+1.e-13)
                for calls,fee,hit,read,repair in rec['cost']:
                    self.assertTrue(1<=calls<=7 and fee>=0 and 0<=read<=3 and repair>=0)
            if k!='clean':
                self.assertEqual(group['loo']['robust']['passed'],16)
                self.assertEqual(p['adapter']['vs_clean']['admit'],'equal')
                self.assertGreater(p['robust']['gain']['box'][0],0)
            else:
                self.assertLess(p['robust']['gain']['box'][1],0)

    def test_minimizer_cover(self):
        t=counterexample()
        a,b=argmin_box(t.pure(1),t.pure(0),t.error)
        self.assertTrue(a<=S//5<=b and b-a<=2)
        self.assertEqual(argmin_box(t.pure(0),ZERO,t.error),[0,S])

    def test_real_public_tree(self):
        # Independent direct integration of a two-law, two-policy mixture.
        e=c.e
        ev=c.ev
        actors=c.setup()
        laws=ev.load_scoring()
        p=e.worlds.sample(e.TRAIN,1,'integration')[0]
        one,n,pin=c.one(p,actors,laws)
        t=c.table([one],'threshold')
        arms=c.GROUPS['threshold']
        w=(F(2,7),F(5,7),F(0),F(0),F(0))
        curve=t.curve(w)
        tree=ev.Plans(p,actors)
        plans=[tuple(tree.walk(arm).items()) for arm in list(arms.values())[:2]]
        for q in [F(0),F(2,3),F(1)]:
            mass={}
            calls=F(0)
            for lr,law in zip((1-q,q),laws,strict=True):
                oracle=e.CTX.Oracle(p,law,e.MODEL['confusion'])
                for wp,plan in zip(w[:2],plans,strict=True):
                    hist,sums=ev.payoff(tree,oracle,plan)
                    calls+=sums[0]*wp*lr
                    for r,prob in hist.items():
                        mass[r]=mass.get(r,F(0))+prob*wp*lr
            actual=e.worlds.summary.metrics(mass,calls,F(0))['J']
            self.assertLessEqual(curve(q),actual)
            self.assertLessEqual(actual,curve(q)+t.error)

if __name__=='__main__':
    unittest.main()
