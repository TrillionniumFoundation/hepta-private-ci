import unittest
from .desk_lazy import pack,unpack,minimum,light,proposal


class TestEvidence(unittest.TestCase):
    def test_bitsets(self):
        ok = []
        for z in range(1024):
            y = z>>5
            if z and (not y or y in (1,2,4,8,16)) and not y&z and (z&31)!=31:
                b = pack(z)
                self.assertEqual(unpack(b),z)
                ok.append(b)
            else:
                with self.assertRaises(ValueError):
                    pack(z)
        self.assertEqual(len(set(ok)),110)
        for b in [b"",b"\x01\x02"]+[bytes([i]) for i in range(256) if bytes([i]) not in ok]:
            with self.assertRaises(ValueError):
                unpack(b)

    def test_timing(self):
        r = [range(5)]
        steps = [(0,0,0,1),(3,0,2,4),(15,0,4,512)]
        self.assertEqual(minimum(r[0],steps),2)
        self.assertEqual(proposal(r,0,0,3,1),pack(3))
        self.assertEqual(proposal(r,0,1,3,2),b"")
        self.assertEqual(light(r,0,1,3,0),pack(3))
        self.assertEqual(light(r,0,0,64,1),b"")
        self.assertEqual(minimum(r[0],[(64,1,1,64)]),0)
