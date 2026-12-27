"""Verify the exact proof trees, true score gradient and retry accounting."""
from retry import (np,F,HERE,panels,build,retime,Game,direct_bound,WIDE,
                   singleton,tag,json,frozen,PAID,retry,UNIT)
from obstruction import Necessary,bottom,RADIUS
from actual import ExactHead
import unittest
import copy


class Retry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=panels(False)['iid'][59]
        cls.old,plans,scores,_=build(cls.p)
        cls.batch=plans['chosen']
        cls.bound=scores['chosen']
        cls.info=json.loads((HERE/'incident.json').read_text())
        assert cls.bound==F(cls.info['required'])

    def test_hard_bound(self):
        data=json.loads((HERE/'obstruction.json').read_text())
        self.assertEqual(data['incident'],tag(self.info))
        for row in data['proofs']:
            i=row['index']
            solver=Necessary(self.p,self.batch[i][1])
            proof=json.loads((HERE/f'proof{i}.json').read_text())
            self.assertEqual(row['certificate'],tag(proof))
            n,b=solver.verify(proof,solver.initial)
            self.assertEqual((n,str(b)),(row['leaves'],row['min_bound_squared']))
            self.assertGreater(b,RADIUS**2)
            bad=copy.deepcopy(proof)
            cur=bad
            while 'left' in cur:
                cur=cur['left']
            cur['weights']=[]
            with self.assertRaises(AssertionError):
                solver.verify(bad,solver.initial)

    def test_true_gradient(self):
        h=ExactHead(self.p,self.batch[5][1])
        rng=np.random.default_rng(287)
        x=rng.normal(size=196)*.01
        _,grad=h.loss(x,2**-16)
        for v in rng.normal(size=(8,196)):
            eps=1.e-7
            diff=(h.loss(x+eps*v,2**-16)[0]-h.loss(x-eps*v,2**-16)[0])/(2*eps)
            self.assertAlmostEqual(float(grad@v),diff,places=7)
        for k in range(160):
            x=F(k,32)
            self.assertLessEqual(float(bottom(x)),np.tanh(float(x)/2)+1.e-15)

    def test_recovered_cost(self):
        mask=[r['original'] for r in self.info['components']]
        out,v,j=retry(self.p,self.old,self.batch,mask)
        self.assertEqual(j,4)
        self.assertEqual(out,singleton(self.batch[4][1]))
        actual=direct_bound(Game(self.p,retime(self.p,self.old)),self.old,out,WIDE)
        self.assertEqual(v,actual)
        self.assertGreater(v,self.bound*F(96,100))
        self.assertLess(v,self.bound)
        empty=retry(self.p,self.old,self.batch,[False]*len(mask))
        self.assertEqual(empty,(singleton(self.old),F(0),None))
        with self.assertRaises(ValueError):
            retry(self.p,self.old,self.batch,[True]*len(mask))

    def test_confirm(self):
        if not (HERE/'retry_pricing.json').is_file():
            self.skipTest('pending confirmation')
        def read(name):
            return json.loads((HERE/f'retry_{name}.json').read_text())
        self.assertEqual(read('frozen'),frozen())
        self.assertEqual(tag(read('frozen')),read('plans')['environment'])
        self.assertEqual(tag(read('plans')),read('results')['plan'])
        self.assertEqual(tag(read('results')),read('pricing')['results'])
        for name,row in read('pricing')['pricing'].items():
            self.assertEqual(tag(read('meter_'+name)),row['meter'])
            for m in PAID:
                x=row['rates'][m]
                self.assertGreater(x['total_s'],x['write_and_check_s'])
                self.assertLessEqual(x['budget']['inside'],x['observed']['inside']+1.e-9)
            lo=read('results')['results'][name]['lower']
            for method in ('direct','first'):
                self.assertGreaterEqual(lo['quick_'+method],lo['unrecovered_'+method])


if __name__=='__main__':
    unittest.main()
