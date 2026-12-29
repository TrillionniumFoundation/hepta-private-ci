"""Edge conditions for the post-hoc order diagnostic."""
import unittest
from timing import Q,PERMS,REVERSE,SHIFT,OUT,all_orders,trust,json,np
from labels import moments


class OrderTests(unittest.TestCase):
    def test_all_permutations(self):
        self.assertEqual(len(np.unique(PERMS,axis=0)),5040)
        self.assertEqual(PERMS[REVERSE].tolist(),list(range(6,-1,-1)))
        self.assertEqual(PERMS[SHIFT].tolist(),[3,4,5,6,0,1,2])

    def test_uniform_coordinate(self):
        g=np.full((7,2),Q)
        residual=np.arange(7)*3579
        _,raw,delta=all_orders(g,residual)
        self.assertTrue(np.all(raw==raw[0]))
        self.assertTrue(np.all(delta==delta[0]))
        g[:,0]=np.arange(7)*31845
        _,raw,delta=all_orders(g,np.full(7,Q//5))
        self.assertTrue(np.all(raw==raw[0]))

    def test_tie_can_break_exact_additivity(self):
        # Integer translation by an odd number does not preserve nearest-even
        # rounding on half-integers. Do not assume a universal zero remainder.
        l=np.zeros((7,1),dtype=np.int64)
        l[0,0]=1
        obs=np.zeros(7,dtype=np.int64)
        p=obs.copy()
        obs[6]=Q
        p[0]=Q//2
        arms=np.stack([obs-p,obs[::-1]-p,obs-p[::-1],obs[::-1]-p[::-1]])
        a,b,c,d=moments(l,arms)[:,0]
        self.assertEqual((a,b,c,d),(0,0,0,1))
        self.assertEqual(a-b-c+d,1)

    def test_trust_projection(self):
        rng=np.random.default_rng(4812)
        raw=rng.integers(-Q,Q+1,(200,33))
        delta=trust(raw)
        self.assertTrue(np.all(abs(delta).sum(1)<=Q//2))
        self.assertTrue(np.all(abs(delta)<=Q//4))
        self.assertTrue(np.all(abs(delta[1:]-delta[:-1]).sum(1)<=2*abs(raw[1:]-raw[:-1]).sum(1)+66))

    def test_report_invariants(self):
        r=json.loads((OUT/'RESULT.json').read_bytes())
        y=json.loads((OUT/'LABELS.json').read_bytes())
        for s in ('first','second'):
            self.assertEqual(r[s]['enumeration']['after']['alternate_equal_total'],0)
            self.assertLess(y[s]['overview']['orders_total'],92*35)
            for tag,z in r[s]['comparisons'].items():
                self.assertEqual(z['counts_and_envelopes']['post_diff'],92)
                v=y[s]['details'][tag]
                self.assertEqual(v['label_order_moved'],v['effects']['labels']['changed_credit'])
                self.assertEqual(v['effects']['residual']['paired_minus_counterfactual'],
                                 z['paired_minus_misaligned'])


if __name__=='__main__':
    unittest.main()
