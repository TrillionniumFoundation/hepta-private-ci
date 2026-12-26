from hashlib import sha256
from itertools import product
import unittest

from edge_packet import (Bits, FRAME, INPUT, ROW, U16, Receiver, encode, features,
                         measure, parse, span, unpack, work)


def small():
    return [[(3,0),(2,2),(1,0)],[(5,1),(0,2)]]


class TestEdge(unittest.TestCase):
    def test_intersections(self):
        # For each pair of row marginals, both endpoints must actually be attainable.
        for n in range(1,6):
            collect = {}
            for x,y in product(range(1<<n),repeat=2):
                key = x.bit_count(),y.bit_count()
                collect.setdefault(key,[]).append((x&y).bit_count())
            for (a,b),opts in collect.items():
                self.assertEqual(span([a],[b],[n]),(min(opts),max(opts)))

    def test_bits(self):
        b = Bits()
        b.field(2,2,2)
        b.field(8,0,13)
        b.field(1001,1,1300)
        key = b.finish()
        r = Bits(key)
        self.assertEqual([r.field(None,x,y) for x,y in [(2,2),(0,13),(1,1300)]],[2,8,1001])
        r.finish()
        with self.assertRaises(ValueError):
            Bits(b"\x03").field(None,0,2)
        with self.assertRaises(ValueError):
            Bits(b"").field(None,0,2)
        r = Bits(b"\x81")
        r.field(None,0,1)
        with self.assertRaises(ValueError):
            r.finish()

    def test_lag(self):
        z = list(features(small()))
        self.assertEqual(z[1],(2+(3<<64)+(1<<128),2))
        self.assertEqual(z[2][0]>>128,(1<<16)+4)
        self.assertEqual(z[3][0],5)

    def test_read_and_replay(self):
        data = INPUT.pack(b"MER1",16,1,2)+b"".join(
            U16.pack(len(b))+b"".join(ROW.pack(*pair) for pair in b) for b in small())
        a,b = (work(data,k) for k in (False,True))
        self.assertEqual(a[:2],b[:2])
        self.assertEqual(len(unpack(a[0])),4)
        for blob in (data[:-1],data+b"\x01"):
            with self.assertRaises(ValueError):
                parse(blob)
        with self.assertRaises(ValueError):
            unpack(a[0]+b"\x00")

    def test_binding(self):
        parts,_ = encode(measure(15,1,small()))
        def read(p):
            return Receiver(15,1,[sha256(p[j]).hexdigest() for j in range(4)])
        r = read(parts)
        r.take(parts[3])
        with self.assertRaises(ValueError):
            r.read(3)
        r.take(parts[0])
        r.take(parts[1])
        with self.assertRaises(ValueError):
            r.read(1)
        r.take(parts[2])
        self.assertEqual(r.read(3).n,5)
        self.assertFalse(r.take(parts[2]))
        r = read(parts)
        bad = bytearray(parts[2])
        bad[-1] ^= 1
        with self.assertRaises(ValueError):
            r.take(bytes(bad))
        bad = list(FRAME.unpack_from(parts[1]))
        bad[5] = bytes(32)
        damaged = parts.copy()
        damaged[1] = FRAME.pack(*bad)+parts[1][FRAME.size:]
        r = read(damaged)
        r.take(parts[0])
        with self.assertRaisesRegex(ValueError,"parent"):
            r.take(damaged[1])
        self.assertEqual(r.read(0).n,5)

    def test_mandatory_joint(self):
        parts,report = encode(measure(15,0,small()))
        r = Receiver(15,0,[v["digest"] for v in report])
        for i in (2,1,0):
            r.take(parts[i])
        with self.assertRaises(ValueError):
            r.read(3)
        r.take(parts[3])
        self.assertEqual(r.read(3).gram[192][192],5)


if __name__=="__main__":
    unittest.main()
