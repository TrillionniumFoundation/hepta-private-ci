import unittest
import numpy as np
from controller import *
from field import Field
from extract import events


class Causal(unittest.TestCase):
    def test_target_mask(self):
        left=['block b0(x:u64)','  u:u64 = const() {"value":33}']
        ks=[]
        for op in OPS:
            example='\n'.join(left+['  z:bool = compare.'+op+'(x,u)','  ret(z)'])
            k=events(example)
            self.assertEqual(len(k),1)
            self.assertEqual(k[0][2],OPS.index(op))
            ks.append(k[0][1])
            self.assertEqual(events(example+'\n  c:usize = const() {"value":0}'),k)
        self.assertEqual(len(set(ks)),1)

    def test_before_reveal(self):
        m=Observer()
        with self.assertRaises(ValueError):
            m.reveal(1)
        m.predict(1)
        with self.assertRaises(ValueError):
            m.predict(2)
        with self.assertRaises(ValueError):
            m.reveal(-1)
        m.reveal(2)
        self.assertEqual(m.tick,1)
        self.assertEqual(np.count_nonzero(m.seen),1)
        self.assertTrue(np.array_equal(m.a[0],m.a[2]))

    def test_online_regret(self):
        m=Observer()
        losses=[]
        for i in range(200):
            y=(i%3) if i<100 else 5
            s=m.predict(10)
            losses.append(-np.log([s[k][y] for k in (*PROFILES,'editor')]))
            m.reveal(y)
        total=np.array(losses).sum(0)
        self.assertLessEqual(total[-1],min(total[:-1])+np.log(8)+1e-12)

    def test_finite_projection(self):
        m=Field('compact')
        before=m.W@m.H.T
        p=np.array([.7,.08,.07,.06,.05,.04])
        q=m.forecast(9,p)
        self.assertLess(np.max(abs(p-q)),1e-6)
        diff=m.W@m.H.T-before
        diff[:,9]=0
        self.assertLess(np.max(abs(diff)),2e-5)
        m.reset()
        np.testing.assert_array_equal(before,m.W@m.H.T)

    def test_single_label(self):
        m=Observer()
        for i in range(200):
            p=m.predict(12)
            for v in p.values():
                self.assertAlmostEqual(v.sum(),1.,12)
                self.assertTrue((v>0).all())
            m.reveal(3)
        self.assertGreater(p['editor'][3],.95)


if __name__=='__main__':
    unittest.main()
