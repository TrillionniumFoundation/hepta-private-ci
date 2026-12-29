"""Synthetic causal and arithmetic regressions."""
import unittest
import numpy as np
from editor import Editor,ordinary,METHODS,REGRET,score,K
from local import ROLES,Local,role,EXPERTS
from grammar import authored
from compact import RoleEditor
from locality import controls,ARMS


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mapping,p=authored()
        cls.static=(mapping,p,p,p.max(axis=1)>.9)

    def test_beta(self):
        p=np.array([[.9,.1],[.8,.2],[.5,.4]])
        out=ordinary(p)
        np.testing.assert_allclose(out,[.5,.74,(.72*.5+.02*.4)/.74])
        self.assertAlmostEqual(ordinary(p,rho=0)[2],.8*.5+.2*.4)

    def test_temporal_mutation(self):
        r=np.random.default_rng(349)
        roles=r.integers(len(ROLES),size=(4,320),dtype=np.uint8)
        p=r.uniform(.001,.2,(4,320,2,K))
        before,info=score(roles,p)
        p[2,256:]=p[2,256:]*.1
        after,_=score(roles,p)
        self.assertTrue(np.array_equal(before[0,:256],after[0,:256]))
        self.assertFalse(np.array_equal(before[0,256],after[0,256]))
        self.assertLessEqual(info['max_prefix_gap'],REGRET+1e-9)

    def test_name_and_boundary(self):
        s=Local(b'node_name '+bytes(54),self.static)
        s.observe(ord('n'))
        self.assertNotIn(bytes([0,ord('n')]),s.parser.memory.rows)
        self.assertEqual(s.dictionary[b'node_'][ord('n')],1)
        self.assertEqual(s.experts()[0],3)
        for y in b'ode_':s.observe(y)
        _,law=s.experts()
        self.assertGreater(law[0,EXPERTS.index('name'),ord('n')],.2)
        self.assertEqual(role(b'  v12',b'v12',True),2)

    def test_state_machine(self):
        e=Editor(self.static)
        with self.assertRaises(ValueError):e.distribution()
        e.start(bytes(64),66)
        with self.assertRaises(ValueError):e.reveal(1)
        with self.assertRaises(ValueError):e.start(bytes(64),0)
        out=e.distribution()
        out.fill(-1)
        row=e.pending[0]
        with self.assertRaises(ValueError):e.distribution()
        with self.assertRaises(ValueError):e.reveal(-1)
        self.assertGreater(e.reveal(111),0)
        self.assertTrue((e.role[np.arange(len(e.role))!=row]==0).all())
        self.assertEqual(e.selector_bytes,1328)
        with self.assertRaises(ValueError):e.reveal(112)

    def test_reset_and_no_future(self):
        a=Editor(self.static)
        b=Editor(self.static,direct=True)
        for gate in (a,b):gate.start(bytes(64),ord('a'))
        for _ in range(320):
            np.testing.assert_array_equal(a.distribution(),b.distribution())
            a.reveal(111)
            b.reveal(111)
        old=a.file.copy()
        a.start(bytes(64),0)
        self.assertTrue(np.array_equal(old,a.file))
        self.assertFalse(a.cold.any() or a.master.any())
        self.assertFalse(a.local.dictionary)
        self.assertEqual(len(a.local.parser.raw),1)

    def test_compact_equivalence(self):
        slim=RoleEditor(self.static)
        full=Editor(self.static)
        self.assertEqual(slim.selector_bytes,576)
        with self.assertRaises(ValueError):slim.reveal(12)
        with self.assertRaises(ValueError):slim.start(bytes(63),10)
        for word in (b'named_value',b'  symbol:'):
            prior=slim.coefficients.copy()
            for machine in (slim,full):machine.start(bytes(64),word[0])
            np.testing.assert_array_equal(slim.coefficients,prior)
            for y in (word*40)[:320]:
                pred=slim.distribution()
                full.distribution()
                np.testing.assert_allclose(pred,full.pending[2][3],atol=1e-15)
                pred.fill(0)
                with self.assertRaises(ValueError):slim.distribution()
                with self.assertRaises(ValueError):slim.reveal(259)
                self.assertGreater(slim.reveal(y),0.)
                full.reveal(y)
                np.testing.assert_array_equal(full.fade,slim.coefficients)
        with self.assertRaises(ValueError):slim.distribution()

    def test_reset_ablation(self):
        rng=np.random.default_rng(12)
        roles=rng.integers(len(ROLES),size=(2,320),dtype=np.uint8)
        p=rng.uniform(.001,.2,(2,320,2,K))
        prior=controls(roles,p)
        p[0,:,:,0]=.99
        later=controls(roles,p)
        for method in ('reset_online','reset_fade'):
            idx=ARMS.index(method)
            np.testing.assert_array_equal(prior[:,:,idx],later[:,:,idx])
        for method in ('warm_online','warm_fade'):
            idx=ARMS.index(method)
            self.assertFalse(np.array_equal(prior[:,:,idx],later[:,:,idx]))

    def test_invalid_data(self):
        with self.assertRaises(ValueError):score(np.zeros((1,320),np.uint8),np.ones((1,320,2,K)))
        with self.assertRaises(ValueError):score(np.full((2,320),9,np.uint8),np.ones((2,320,2,K)))


if __name__=='__main__':
    unittest.main()
