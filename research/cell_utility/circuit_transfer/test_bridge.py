import unittest
from fractions import Fraction as Q

import numpy as np

import bridge as b
from bridge_trial import compare
from teachers import prefix


class Bridge(unittest.TestCase):
    def test_action_map(self):
        p = prefix.Prefix()
        p.observe_action(prefix.ACTIONS["retail"].index("get_order_details"),False)
        p.observe_action(prefix.ACTIONS["retail"].index("get_user_details"),False)
        p.observe_user("yes help payment")
        raw = np.array([(*p.before("tool"),1)])
        x = b.shared(raw,"retail")[0]
        self.assertEqual(x.shape,(24,))
        self.assertEqual(x[7:13].tolist(), [0,1,0,0,0,0])
        self.assertEqual(x[13:19].tolist(), [0,1,0,0,0,0])
        self.assertEqual(x[19:].tolist(),[1]*5)
        p.observe_action(14,False)
        y = b.shared(np.array([(*p.before("tool"),1)]),"telecom")[0]
        self.assertEqual(y[12],1)
        with self.assertRaises(ValueError):
            b.category("out_of_scope")
        with self.assertRaises(ValueError):
            b.shared(raw*2,"retail")

    def test_roles(self):
        for s in b.SCENES:
            for h in range(4):
                for i in set(range(4))-{h}:
                    old,new,held = b.roles(s,h,i)
                    self.assertEqual({j for _,j in old},set(range(4))-{h,i})
                    self.assertEqual(len({k for k,_ in old}),2)
                    if s in b.TOPICS:
                        self.assertTrue(all(k not in b.TOPICS for k,_ in old))
                    self.assertEqual((new,held),((s,i),(s,h)))
        with self.assertRaises(ValueError):
            b.roles("retail",1,1)

    def test_dependent_history(self):
        rng = np.random.default_rng(42)
        z = rng.integers(0,2,(60,24)).astype(float)
        x = rng.integers(0,2,(517,24)).astype(float)
        x[:,2]=x[:,3]
        y = rng.choice([-1.,1.],517)
        t = rng.choice([-1.,1.],60)
        g = z.T@z
        w0 = b.factor(g+4*np.eye(24),z.T@t)
        for a in b.ALPHAS.values():
            values,penalty,trace = b.stream(g,w0,x,y,a)
            self.assertEqual(trace["batches"],65)
            self.assertLess(trace["delete_error"],1.e-10)
            for n in values:
                m = np.vstack([x[:n], 2*np.eye(24),np.sqrt(a)*z])
                rhs = np.concatenate([y[:n], 2*w0,np.sqrt(a)*(z@w0)])
                w = np.linalg.lstsq(m,rhs,rcond=None)[0]
                np.testing.assert_array_equal(values[n],b.quantize(w))
            self.assertAlmostEqual(penalty[-1],np.linalg.norm(z@(w-w0))**2,places=9)

    def test_macro_and_tie(self):
        rows = [prefix.Step(k,str(i),"c",True,(),0,False) for i,k in enumerate("aaabc")]
        groups = b.weights(rows,{"a":1,"b":1,"c":2},np.ones(5,bool))
        hits = np.array([1,0,1,0,1])
        self.assertEqual(sum(Q(int(hits[g].sum()),d) for d,g in groups), Q(2,3))
        p = b.Panel(None,np.ones((5,24),dtype=np.int64),1-2*hits,(),dict(full=groups))
        self.assertEqual(p.measure(np.zeros(24,np.int64))["full"],Q(2,3))
        entries = {k:dict(full=Q(1,2),old_full=Q(1,2)) for k in (*b.LABELS,*b.RULES)}
        self.assertFalse(compare({"128":entries})["128"]["joint"])
