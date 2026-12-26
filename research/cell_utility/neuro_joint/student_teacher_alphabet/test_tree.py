from unittest import TestCase

from . import tree as f

np=f.np


class Exchange(TestCase):
    def test_sizes(self):
        self.assertEqual(f.ledger(128,2,128)["sends"],94)
        self.assertEqual(f.width(21,3),1)
        self.assertEqual(f.width(22,3),2)
        self.assertEqual(f.width(9,4),1)
        self.assertEqual(f.width(10,4),2)
        self.assertRaises(ArithmeticError,f.width,48,4)
        self.assertRaises(ArithmeticError,f.ledger,16,2,128)

    def test_live(self):
        with f.compiled() as (exe,info):
            for d in (2,3,4):
                tags=np.random.default_rng(100).integers(0,d,(128,48),dtype=np.uint8)
                for j in range(d):
                    tags[j,:]=j
                for batch in f.BATCHES:
                    # Minimize serial work while covering all frame sizes and endpoints.
                    n=max(d,batch)
                    out,bill,times=f.exchange(exe,tags[:n],d,batch)
                    self.assertTrue(np.array_equal(out,f.a.indices(tags[:n],d)))
                    self.assertEqual(bill["wire"],bill["sends"]*n)
                    self.assertEqual(bill["frames"],94*(n//batch))
