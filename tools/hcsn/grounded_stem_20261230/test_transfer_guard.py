"""Independent arithmetic and protocol invariants. No persisted study results used."""
import unittest
import numpy as np
import transfer_guard as tg
import transfer_chain as tc


class Transfer(unittest.TestCase):
    def test_existing_geometry(self):
        tg.grid_checks()
        self.assertEqual(len(tg.FULL),28561)
        np.testing.assert_array_equal(tg.positions(tg.FULL),np.arange(len(tg.FULL)))
        np.testing.assert_array_equal(tg.LAGRANGE[tg.positions(tg.PANEL)],np.eye(16))

    def test_writer_moments(self):
        w,g=tg.derive()
        seed=tg.Editor(np.eye(32)).writer()
        np.testing.assert_array_equal(w['g0'],seed)
        # C3 = I/64 + G1/512 + G2/128 + G3/32
        exact=tg.Editor((8*np.eye(32)+g[0]+4*g[1]+16*g[2])/512).writer()
        np.testing.assert_allclose(exact,w['g3'],rtol=0,atol=1e-11)
        self.assertAlmostEqual(np.linalg.norm(w['g0']-w['g3']),np.linalg.norm(w['random']-w['g0']))
        with self.assertRaises(ValueError):
            tg.Editor(np.eye(32)).update([tg.PANEL])

    def test_equality_is_rejected(self):
        old=tg.GRID
        new=old+1
        same=(np.ones(len(old)),np.ones(len(old)),np.ones(len(old),bool))
        for bounds in [(same,same),(None,same),(same,None)]:
            diff,ok=tg.approve(old,new,*bounds)
            self.assertFalse(ok.any())
            np.testing.assert_array_equal(diff,0)

    def test_unobservable_other_plant(self):
        case=tg.counterexample()
        self.assertLess(case['approved_sse'],case['old_sse'])
        self.assertGreater(case['false_host_sse'],case['old_sse'])

    def test_exhaustive_against_dense_search(self):
        for family in ('twist','tensor','snap'):
            env=tg.environment(family,550005)
            samples=env(tg.PANEL)
            h=tg.BUDGET[family]
            old=tg.proposals(samples,{})[tg.ANCHOR]
            anchor=tg.interval(samples,old,h)
            cmd,ok,_=tc.search(samples,h,old,anchor)
            lo,hi=tg.bounds(samples,tg.FULL,h)
            for j in range(0,len(old),11):
                d=np.maximum(abs(tg.GRID[j]-lo),abs(tg.GRID[j]-hi))
                costs=(d*d).sum(1)
                hit=int(costs.argmin())
                self.assertEqual(ok[j],costs[hit]<anchor[0][j])
                np.testing.assert_array_equal(cmd[j],tg.FULL[hit] if ok[j] else old[j])


if __name__=='__main__':
    unittest.main()
