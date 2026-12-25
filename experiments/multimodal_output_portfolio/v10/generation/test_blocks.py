"""Verify the two joint input laws by enumerating draws under a two-observation example."""
import unittest
from itertools import product
from blocks import rows,PLAN,WEIGHT,np,ETA,ROOT,hashlib,json


class Blocks(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(PLAN),330)
        self.assertEqual(len(set(map(tuple,PLAN))),330)
        np.testing.assert_array_equal(WEIGHT.sum(1),1.)

    def test_laws(self):
        x=np.random.default_rng(17297).random((2,3,8))
        laws=rows(x)
        for name,draws in (("shared",[(0,)*4,(1,)*4]),("independent",list(product((0,1),repeat=4)))):
            m,mv=laws[name]
            sample=np.stack([sum(x[q,:,PLAN[:,i]].T for i,q in enumerate(ids))/4 for ids in draws])
            np.testing.assert_allclose(np.exp(ETA*sample).mean(0),m)
            np.testing.assert_allclose(sample.mean((0,1))+ETA/2*sample.var((0,1)),mv)

    def test_archive(self):
        data=json.loads((ROOT/"block_results.json").read_text())
        self.assertEqual(hashlib.sha256((ROOT/"stratified.npz").read_bytes()).hexdigest(),data["sha256"])
        for key in ("test","shift"):
            for law in ("shared","independent"):
                report=data[key][law]
                self.assertLessEqual(report["oracle"],report["selected"]["exact"]+1.e-12)
                if law=="shared":
                    self.assertLessEqual(report["oracle_continuous"],report["oracle"]+1.e-8)
                    self.assertLessEqual(report["selected"]["continuous"],report["selected"]["lottery"]+1.e-12)
        self.assertLess(data["config"]["gap"],1.e-7)


if __name__=="__main__":
    unittest.main()
