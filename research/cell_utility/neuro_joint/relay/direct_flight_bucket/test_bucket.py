import unittest
from ..direct_flight_rank import rank
from .bucket import CODES, ORDERED, Bucket, MASS, certificate, decode, END


class PrefixTest(unittest.TestCase):
    def test_sharp(self):
        data = certificate()
        self.assertEqual(data["maximum"], 158)
        self.assertEqual(data["cases"]["144"]["words"], 59546)
        self.assertEqual(data["cases"]["158"]["words"], 65336)
        self.assertGreater(data["cases"]["159"]["kraft"], data["unit"]*65536)
        self.assertRaises(ValueError, Bucket.make, 159)
        feasible = [d for d in range(256) if 144*d+((255-d)*144+255)//256 <= 65535-256*144]
        self.assertEqual(max(feasible), 198)

    def test_order(self):
        for code in [CODES[k] for k in ORDERED]+[Bucket.make(158)]:
            limit = 158 if getattr(code, "limit", 144) == 158 else 144
            for mask in (0, 73):
                frames = [code.encode(i+1, mask) for i in range(limit)]
                for i, frame in enumerate(frames, 1):
                    for j in range(1, limit+1):
                        if i != j:
                            self.assertRaises(ValueError, decode, code, j, frame)
                        else:
                            self.assertEqual(decode(code, j, frame), mask)

    def test_shells(self):
        for n, count in enumerate(rank.TOTAL):
            for x in {0, count//2, count-1}:
                value = rank.restore(n, x)
                for i in (1, 70, 144):
                    old = rank.packet(i, value)
                    for kind in ORDERED:
                        code = CODES[kind]
                        raw = code.encode(i, value)
                        self.assertEqual(decode(code, i, raw), value)
                        penalty = int(kind == "header" and old[2] > 198)
                        bonus = int(kind != "full" and value == 0)
                        self.assertEqual(len(raw), len(old)-1+penalty-bonus)
                        if kind == "header":
                            self.assertTrue(raw.endswith(old[3:]))
                        self.assertFalse(raw.startswith(END) or END.startswith(raw))
                        for cut in range(len(raw)):
                            self.assertRaises(ValueError, decode, code, i, raw[:cut])
                        self.assertRaises(ValueError, decode, code, i, raw+bytes(1))

    def test_padding(self):
        for n in (144, 158):
            code = Bucket.make(n)
            for k in range(1, 49):
                if MASS[k]*n % 256**k:
                    bad = ((code.starts[k] << (8*k))+n*MASS[k]).to_bytes(k+2, "big")
                    self.assertRaises(ValueError, decode, code, 1, bad)
            for x in range(code.starts[-1], 65536):
                self.assertRaises(ValueError, decode, code, 1, x.to_bytes(2, "big"))
        for kind in ORDERED:
            code = CODES[kind]
            self.assertRaises(ValueError, decode, code, 1, END)
            self.assertRaises(ValueError, code.encode, 145, 3)
            self.assertRaises(ValueError, code.encode, 0, 3)
            self.assertRaises(ValueError, code.encode, 1, 1 << 384)
