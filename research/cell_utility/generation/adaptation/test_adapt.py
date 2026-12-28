import unittest
import numpy as np
from .tune import tune,clone,objective
from .study import gates,evaluate,predictor,PRIMARY
from ..neural.network import init,prepare,run
from ..teachers.fit import table,pack,same


class Checks(unittest.TestCase):
    def setUp(self):
        self.items = [[b'a',b'bc'],[b'cx'],[b'abc',b'\x01a']]
        self.table = table(self.items)
        self.w = init(1,width=4,hidden=6)

    def test_untouched_base_and_order(self):
        frozen = clone(self.w)
        states,_ = tune(self.w,self.table,1)
        single,_ = tune(self.w,self.table,1,(4,))
        self.assertTrue(same(states[4],single[4]))
        self.assertTrue(same(self.w,frozen))
        self.assertLess(objective(states[12],self.table),objective(self.w,self.table))
        self.assertFalse(any(np.shares_memory(x,y) for x,y in zip(states[1],states[4])))

    def test_first_step(self):
        x,y,n,_,_ = prepare(self.table)
        _,g = run(self.w,x,y,n/n.sum())
        states,c = tune(self.w,self.table,7,(1,))
        self.assertEqual(c[1]['steps'],1)
        for p,grad,new in zip(self.w,g,states[1]):
            np.testing.assert_allclose(p-.001*grad/(abs(grad)+1e-8),new,atol=1e-7)

    def test_predictive(self):
        q = np.unique(self.table[0]>>9)[:,None]*512+np.arange(257)
        p = predictor(self.w,q.ravel()).reshape(q.shape)
        np.testing.assert_allclose(p.sum(axis=1),1,atol=2e-6)
        self.assertTrue(np.all(p>0))

    def test_task_weights(self):
        raw,p = pack(self.items)
        m,r = evaluate(p,p.group,np.zeros(len(p.size),bool),{PRIMARY:p.size,
                        'fixed':p.size*2,'pooled':p.size*3,'tune4_R':p.size*.995})
        self.assertEqual(m[PRIMARY]['task'],1.)
        self.assertTrue(all(x['passed'] for x in gates(r,'o4',0).values()))
        r['fixed'] = r[PRIMARY].copy()
        self.assertFalse(gates(r,'o4',0)['fixed']['passed'])
        self.assertTrue(gates(r,'gpt',0)['pooled']['passed'])
