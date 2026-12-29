import unittest
import numpy as np
from crosslex import ppm,forecast,Counts,block_scores
from check import reference_symbol


class Tests(unittest.TestCase):
    def test_exclusion(self):
        # The high-order count of symbol 1 excludes even a very large lower-order count.
        hi={1:3,2:1}
        lo={1:500,3:1,4:1}
        c,d=ppm([hi,lo])
        self.assertAlmostEqual(c[1],3/6)
        self.assertAlmostEqual(d[1],5/8)
        self.assertAlmostEqual(c[3],(2/6)*(1/4))
        self.assertAlmostEqual(d[3],(2/8)*(1/4))
        self.assertAlmostEqual(c[0],(2/6)*(2/4)/252)
        self.assertTrue(np.array_equal(c,ppm([hi,{3:1,4:1}])[0]))

    def test_empty_and_full(self):
        self.assertTrue(np.array_equal(ppm([{}])[1],np.full(256,1/256)))
        for rows in [[{i:i+1 for i in range(256)}],
                     [{1:2},{0:1,1:1},{i:1 for i in range(256)}]]:
            for method,v in zip('CD',ppm(rows)):
                self.assertAlmostEqual(float(v.sum()),1.)
                self.assertTrue((v>0).all())
                self.assertTrue(np.allclose(v,[reference_symbol(rows,k,method)
                   for k in range(256)],rtol=1e-13,atol=0))

    def test_segment_boundary(self):
        counts=Counts()
        counts.feed(bytes([1,1,1,1]))
        counts.feed(bytes([2,3]))
        self.assertEqual(counts.rows[bytes([1])],{1:3})
        self.assertEqual(counts.rows[b''],{1:4,2:1,3:1})
        self.assertNotIn(bytes([1,2]),counts.rows)
        self.assertNotIn(bytes([1,1,1,1]),counts.rows)

    def test_prior_and_mutation(self):
        prior=np.full((2,256,256),1/256)
        b=bytes(385)
        a,_=block_scores(b,{},prior)
        changed,_=block_scores(bytes(321)+bytes([1])*64,{},prior)
        self.assertTrue(np.array_equal(a[:3],changed[:3]))
        self.assertFalse(np.array_equal(a[3],changed[3]))
        self.assertTrue(np.array_equal(a[:,0],a[:,4]))
        self.assertTrue(np.allclose(a[:,3],np.log(256)))

    def test_normalization(self):
        memory=Counts()
        memory.feed(bytes(range(256)))
        series=memory.context(bytes([1,2]))
        out=forecast(np.full((2,256),1/256),series,series)
        self.assertEqual(out.shape,(8,256))
        self.assertTrue((out>0).all())
        self.assertTrue(np.allclose(out.sum(1),1,atol=1e-12,rtol=0))


if __name__=='__main__':
    unittest.main()
