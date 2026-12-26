from unittest import TestCase

from . import measure as m


class Decisions(TestCase):
    def test_changes(self):
        old = bytearray(3*m.N)
        new = old.copy()
        old[1] = old[127] = old[511+512] = new[1] = new[2*512] = 1
        delta = m.differences(bytes(new),bytes(old))
        self.assertEqual(delta["crossed_too_late"],1)
        self.assertEqual(delta["crossed_too_soon"],1)
        self.assertEqual(delta["first_disagree"],2)
        self.assertEqual(delta["false_positive"],1)
        self.assertEqual(delta["false_negative"],2)
        self.assertEqual(delta["checkpoints"],{"128":1,"512":1})

    def test_peak(self):
        codes = bytes(m.N)+bytes([6])*m.N
        flags = bytearray()
        for symbol in (0,6):
            f = m.s.a.FACTORS[symbol]
            flags.extend(f**j>=m.s.a.BUDGET for j in range(1,m.N+1))
        ref,stats = m.reference_metrics(codes,bytes(flags))
        self.assertEqual(ref["decisions"]["crossed"],1)
        self.assertGreater(ref["peak_pair_bytes"],m.e.STATE.size)
        self.assertRaises(ArithmeticError,m.reference_metrics,codes,bytes(len(codes)))

    def test_frames(self):
        self.assertEqual(m.wire(12,6144)["input_bytes"],(20+512)*12)
        self.assertEqual(m.wire(12,6144)["output_bytes"],(8+512)*12)
        self.assertEqual(m.wire(6144,6144)["output_bytes"],9*6144)
