from unittest import TestCase

from . import rust as r


class Readout(TestCase):
    def test_sum(self):
        payload = bytes(512)+bytes([6])*512+(bytes(range(7))*74)[:512]
        counts = r.prefix(payload)
        rows,layout = r.model()
        # Independent unscaled integer dot products, including cross-limb carries.
        self.assertEqual(len(rows),12)
        weights = r.np.array(rows,dtype=r.np.int64)[:,:-1]
        logits = (counts*r.VECTOR)@weights.T
        self.assertFalse((logits%r.Q).any())
        self.assertGreater(logits.max()//r.Q,r.MASK)
        totals = r.recover(logits//r.Q,layout,counts)
        for bits,vals in totals.items():
            layer = r.s.create(bits)
            self.assertEqual(vals[511],max(layer.bias)*512)
            self.assertEqual(vals[1023],min(layer.bias)*512)
        mutated = logits//r.Q
        mutated[-1,-1] += 1
        self.assertRaises(ArithmeticError,r.recover,mutated,layout,counts)

    def test_lengths(self):
        for bad in (b"",bytes(511),bytes(513),bytes(511)+b"\x07",bytes(33*512)):
            self.assertRaises(ArithmeticError,r.prefix,bad)
