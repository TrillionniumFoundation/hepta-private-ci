import unittest
import numpy as np

from .drift import Decoder, drift, metrics, swaps


class KeyTests(unittest.TestCase):
    def test_ambiguous(self):
        a = Decoder(['bac', 'acb'])
        self.assertIsNone(a.recover('abc','reverse'))
        b = Decoder(['bac','abc','acb'])
        self.assertEqual(b.recover('abc','reverse'),1)

    def test_token_boundaries(self):
        self.assertEqual(drift('bb 33 apple'),'bb 33 paple')
        self.assertEqual(list(swaps('a11b c')),[])
        self.assertEqual(drift('xx'),'xx')
        self.assertEqual(drift('de11'),'ed11')

    def test_conservative(self):
        d = Decoder(['left','right','eraly book','early'])
        self.assertEqual(d.recover('elft','reverse'),0)
        self.assertIsNone(d.recover('elft','careful'))
        self.assertEqual(d.recover('irght','careful'),1)
        self.assertIsNone(d.recover('eraly','careful'))
        self.assertIsNone(d.recover('eraly obok','careful'))
        with self.assertRaises(ValueError):
            d.recover('right','unknown')

    def test_score(self):
        g = np.arange(5)
        a = g.copy()
        a[[0,1]] = [1,0]
        m = metrics(a,g,g)
        self.assertEqual(m['added_false_reject'],1)
        self.assertEqual(m['added_false_accept'],1)
        self.assertEqual(m['regressions'],2)
        self.assertEqual(m['recoveries'],0)
        self.assertEqual(m['macro_recall'],.6)
