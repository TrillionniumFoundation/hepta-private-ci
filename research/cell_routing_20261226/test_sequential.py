from itertools import combinations
import unittest

from sequential import decide,without_replacement


class TestSequential(unittest.TestCase):
    def test_small_families(self):
        # Enumerate every binary population order, including adaptive stopping.
        for n,g,b,h in ((8,2,4,3),(9,1,6,4),(12,4,7,6)):
            for m in range(n+1):
                accept = total = 0
                for places in combinations(range(n),m):
                    bits = [j in places for j in range(n)]
                    count,seen,a = decide(bits,n,g,b,h)
                    self.assertTrue(1<=count<=n)
                    self.assertEqual(seen,sum(bits[:count]))
                    total += 1
                    accept += a
                if m<=g:
                    self.assertLessEqual((total-accept)*h,total)
                if m>=b:
                    self.assertLessEqual(accept*h,total)

    def test_unfinished(self):
        with self.assertRaisesRegex(ValueError,"without decision"):
            decide([True,False])
        with self.assertRaisesRegex(ValueError,"threshold"):
            decide([],16,7,6)
        with self.assertRaisesRegex(ValueError,"binary"):
            decide([1,0])

    def test_permutation(self):
        for n in (1,11,256,1024):
            for j in range(5):
                self.assertEqual(sorted(without_replacement(n,j)),list(range(n)))

    def test_exclusion(self):
        self.assertEqual(decide([True,True],8,1,3,100),(2,2,0))
        self.assertEqual(decide([False]*6,8,1,3,100),(6,0,1))


if __name__=="__main__":
    unittest.main()
