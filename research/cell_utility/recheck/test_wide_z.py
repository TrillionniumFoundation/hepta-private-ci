import base64
import zlib
import unittest
from .wide_peer import ROW
from .wide_z import forward,restore


class Deflate(unittest.TestCase):
    def test_extent(self):
        z = zlib.compress(b"x")
        self.assertEqual(restore(z),b"x")
        for x in [z+z,z+b"!",z[:-1],zlib.compress(bytes(73+128*ROW.size))]:
            with self.assertRaises(ValueError):
                restore(x)

    def test_delivery(self):
        b = "ab"*32
        def start(i):
            raw = ROW.pack(16*i,17,bytes([1])+bytes(88))
            payload = base64.b64encode(zlib.compress(raw)).decode()
            return forward(dict(phase=0,rank=i,basis=b,own=payload))["send"]
        a,c = start(0),start(1)
        query = dict(phase=1,rank=0,basis=b,left=a,right=c)
        self.assertEqual(forward(query)["bytes"],72+2*ROW.size)
        for bad in [dict(left=c),dict(right=a),dict(basis="ca"*32),dict(rank=2)]:
            with self.assertRaises(ValueError):
                forward(dict(query,**bad))
