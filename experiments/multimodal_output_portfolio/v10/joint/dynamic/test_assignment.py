"""Small independent exhaustive checks of quotas, dual gaps and information flow."""
from assignment import *
from control import prepare,start,inputs,evaluate,AGE
from test_network import example
import itertools,unittest


class QuotaTests(unittest.TestCase):
    def test_hungarian(self):
        rng=np.random.default_rng(529)
        for n in range(1,8):
            slots=rng.integers(5,size=n)
            counts=np.bincount(slots,minlength=5)
            for logits in (rng.normal(size=(n,5)),np.zeros((n,5)),rng.integers(-2,3,(n,5)).astype(float)):
                sol,gap=assignment(logits,counts)
                best=max(logits[np.arange(n),list(ix)].sum() for ix in itertools.permutations(slots))
                self.assertAlmostEqual(logits[np.arange(n),sol].sum(),best)
                self.assertLess(gap,1.e-11)
        with self.assertRaises(ValueError):
            assignment(np.ones((3,2)),np.ones(2,int))

    def test_apportion(self):
        for n in range(1,27):
            counts=allocate(n,BALANCED)
            self.assertEqual(counts.sum(),n)
            self.assertTrue(np.all(counts[BALANCED==0]==0))
            if n%8==0:
                for idx in (A,B):
                    np.testing.assert_array_equal(np.bincount(idx,weights=counts),np.array([0]+[n//4]*4))

    def test_execution(self):
        data=example(24)
        actor,words,labels,a,v=data
        _,x,y=g.packet(data)
        prep=prepare(x,y)
        p=start(29)
        features=inputs(prep,x)
        counts_list=[allocate(len(words),weights) for weights in
                     (BALANCED,np.ones_like(A),np.where(A,0,1))]
        for clock in ("feedback","committed"):
            for mode in g.MODES:
                stage=evaluate(p,prep,mode,clock,features,y)[-1]
                for q in counts_list:
                    out,paths,mac,gap,_=execute_quota(p,prep,mode,clock,words,a[:,:20],v[:,:5],q)
                    self.assertEqual(mac.sum(),MAC@q)
                    self.assertLess(gap,1.e-10)
                    err=g.errors(out,y,prep["variance"],True)[0]
                    reference=stage[np.arange(len(actor))[:,None],AGE[paths],np.arange(4)]
                    np.testing.assert_allclose(err,reference)
                    audio=a[:,:20].copy()
                    audio[:,12:]=.87
                    frames=v[:,:5].copy()
                    frames[:,3:]=.25
                    perturbed=execute_quota(p,prep,mode,clock,words,audio,frames,q)[1]
                    np.testing.assert_array_equal(A[paths],A[perturbed])
                    if clock=="committed":
                        np.testing.assert_array_equal(paths,perturbed)


if __name__=="__main__":
    unittest.main()
