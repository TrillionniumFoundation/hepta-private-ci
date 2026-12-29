import itertools
import json
from pathlib import Path
import runpy
import unittest

root=Path(__file__).parent
methods=runpy.run_path(str(root/"verify479.py"))
compare=methods["contrast"]
def tie(d,n):
    return compare({"digit":d},{"digit":[0]*len(d),"mse":1},n)["tv_to_tie"]

class Audit(unittest.TestCase):
    def test_extrema(self):
        self.assertIsNone(tie([1,2,3],[5,3,2]))
        self.assertEqual(tie([-1,1],[5,5]),0)
        self.assertEqual(tie([-2,-1,0],[1,2,1]),.75)
        self.assertEqual(tie([2,1,0],[1,2,1]),.75)

    def test_exhaustive_integer_grid(self):
        # All tie vertices of a three-class (+/-1,0) simplex are on grid 1/12
        # for initial weights in sixths. The original estimator uses fractions.
        grid=lambda n:[(i,j,n-i-j) for i in range(n+1) for j in range(n+1-i)]
        for delta in itertools.permutations([-1,0,1]):
            feasible=[q for q in grid(12) if sum(x*y for x,y in zip(q,delta))==0]
            for p in grid(6):
                reference=min(sum(abs(2*i-j) for i,j in zip(p,q)) for q in feasible)/24
                self.assertEqual(tie(delta,p),reference)
    def test_replay(self):
        got=methods["run"](json.loads((root/"metrics479.json").read_bytes()))
        self.assertEqual(json.loads(json.dumps(got)),json.loads((root/"results479.json").read_bytes()))
        self.assertEqual(got["training"]["valid"],5532940)
        self.assertEqual(got["training"]["unique"],256)

if __name__=="__main__":
    unittest.main()
