from itertools import product
import unittest

from prefix import Q
from .codec import decode, encode, intervals, rows, model, NATIVE, PLAIN


class Code(unittest.TestCase):
    def test_shortest(self):
        alphabet = [(), (1,), (2,), (1, 2)]
        for stream in product(alphabet, repeat=3):
            for values in ((Q//2,)*5, (1, Q-1, 17, 12345, Q//4), None):
                data = encode(stream, values)
                self.assertEqual(decode(3, data, values), stream)
                if values is None:
                    continue
                a, b, d = 0, 1, 1
                for state, symbol in rows(stream):
                    lo, hi = intervals(values[state])[symbol:symbol+2]
                    a, b, d = (a*2**27+(b-a)*lo, a*2**27+(b-a)*hi, d*2**27)
                for length in range(len(data)):
                    q = 256**length
                    self.assertGreaterEqual(((q*a+d-1)//d)*d, q*b)
                self.assertLess(int.from_bytes(data, "big")*d, 256**len(data)*b)
                with self.assertRaises(ValueError):
                    decode(3, data+b"\0", values)

    def test_bounds(self):
        self.assertEqual(encode([()], (Q//2,)*5), b"")
        self.assertEqual(decode(1, b"", (Q//2,)*5), ((),))
        self.assertEqual(model(PLAIN, [], [[1, 1]]*5), model(NATIVE, [Q//2]*5, []))
        self.assertEqual(decode(1, encode([(1,)*64], None), None), ((1,)*64,))
        with self.assertRaises(ValueError):
            encode([(1,)*65], None)
