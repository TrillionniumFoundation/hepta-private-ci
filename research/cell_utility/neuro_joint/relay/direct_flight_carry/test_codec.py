from io import BytesIO
import unittest
from ..direct_flight_mux.code import END
from .codec import SUPPORT, SLOTS, INF, BASE, prefix, encode, decode, receive


class PriceBlock(unittest.TestCase):
    def test_lengths(self):
        for n in range(SLOTS+1):
            prices = {i: (i*8887) % INF for i in range(n)}
            frame = prefix(prices)
            self.assertLessEqual(len(frame), 6*n)
            for mask in (0, 57, (1 << 384)-1):
                payload = encode(143, mask, prices)
                self.assertEqual(payload, frame+SUPPORT.encode(143, mask))
                self.assertEqual(decode(143, payload), (mask, prices))
        for k in range(384):
            for value in (0, INF-1):
                raw = encode(1, 0, {k: value})
                self.assertEqual(len(raw), 7)
                self.assertEqual(decode(1, raw), (0, {k: value}))
        self.assertRaises(ValueError, prefix, {384: 1})
        self.assertRaises(ValueError, prefix, {10: INF})

    def test_invalid(self):
        self.assertRaises(ValueError, encode, 12, 0, {0: 0})
        self.assertRaises(ValueError, decode, 12, prefix({2: 3})+SUPPORT.encode(12, 0))
        self.assertRaises(ValueError, decode, 1, END)
        for marker in range(238, 256):
            self.assertRaises(ValueError, decode, 1, bytes([marker, 0]))
        for n in (0, 1, 2, 3, 385, 65535):
            self.assertRaises(ValueError, decode, 1, bytes([BASE+4])+n.to_bytes(2, "big")+bytes(2200))
        for pair in ((1, 1), (3, 2), (2, 384), (8, 10)):
            word = ((pair[0] << 41)+pair[1]) << 32
            if pair == (8, 10):
                word |= 1 << 86
            raw = bytes([BASE+2])+word.to_bytes(11, "big")+bytes(1)
            self.assertRaises(ValueError, decode, 1, raw)
        for slot, value in ((384, 0), (1, INF)):
            msg = ((BASE << 40)+(slot << 32)+value).to_bytes(6, "big")+bytes(1)
            self.assertRaises(ValueError, decode, 1, msg)

    def test_ordinal(self):
        for n in (0, 1, 2, 3, 4, 255, 384):
            record = {i: 2*i for i in range(n)}
            frame = encode(1, 8, record)
            for cut in range(len(frame)):
                self.assertRaises(ValueError, decode, 1, frame[:cut])
            self.assertRaises(ValueError, decode, 1, frame+bytes(1))
            for j in range(2, 145):
                self.assertRaises(ValueError, decode, j, frame)

    def test_concatenated(self):
        rows = [(j, (1 << (j % 128))-1, {} if j % 12 == 0 else {i: j for i in range(j % 8)})
                for j in range(1, 145)]
        stream = BytesIO(b"".join(encode(*r) for r in rows)+END)
        for j, mask, records in rows:
            a, b, n = receive(j, stream.read)
            self.assertEqual((a, b, n), (mask, records, len(encode(j, mask, records))))
        self.assertEqual(stream.read(), END)
