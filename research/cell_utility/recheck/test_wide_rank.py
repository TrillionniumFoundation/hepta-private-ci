import unittest
from math import comb
import zlib
from .wide_peer import envelope,BITS
from .wide_rank import number,invert,expand,compact,unpack,encode,inflate,space

B = b"c"*32


class Rank(unittest.TestCase):
    def test_exhaustive(self):
        for n in range(13):
            for x in range(1<<n):
                k = x.bit_count()
                u = number(x)
                self.assertLess(u,comb(n,k))
                self.assertEqual(x,invert(n,k,u))

    def test_layers(self):
        for k in range(1,BITS+1):
            size = comb(BITS,k)
            for r in (0,size//2,size-1):
                x = invert(BITS,k,r)
                self.assertEqual((x.bit_count(),number(x)),(k,r))
                b = compact(x)
                self.assertEqual(expand(b,0),(x,len(b)))
            with self.assertRaises(ValueError):
                invert(BITS,k,size)

    def test_reject(self):
        bad = [b"",b"x",b"\x01\0",b"\x01\0\xff\xff",b"\0\0"+bytes(89),
               b"\0\0"+(1).to_bytes(89,"little"),
               (355).to_bytes(2,"little")+bytes(space(355))]
        for buf in bad:
            with self.assertRaises(ValueError):
                expand(buf,0)
        rows = [(0,17,1),(3,34,7)]
        packet = encode(rows,1,B)
        self.assertEqual(unpack(packet,1,B),rows)
        for p,k in [(packet,2),(packet[:-1],1),(packet+b"x",1)]:
            with self.assertRaises(ValueError):
                unpack(p,k,B)
        with self.assertRaises(ValueError):
            encode(rows[::-1],1,B)
        z = zlib.compress(envelope(rows,1,7,B))
        self.assertEqual(inflate(z,1,B),rows)
        for buf in [z[:-1],z+b"!",zlib.compress(bytes(12000))]:
            with self.assertRaises(ValueError):
                inflate(buf,1,B)
