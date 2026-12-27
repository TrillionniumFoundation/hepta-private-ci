from struct import pack
import unittest
from .cell import Client, rule, LANE


def ready(permission=True):
    unit=Client((1,0,0),permission)
    unit.receipt(b"\0")
    unit.decide(33)
    unit.close([(t*LANE+j,33) for t in range(3) for j in range(24)])
    return unit


def frame(serial,positive,h=33):
    return pack("<BHBH",1,serial,positive,h)


class TestCell(unittest.TestCase):
    def test_cost_boundary(self):
        self.assertEqual([rule(pair) for pair in [None,(1,4),(1,3),(1,0)]],[0,0,2,3])

    def test_duplicate_delayed(self):
        u=ready()
        u.receipt(frame(0,1))
        mask=u.decide(33)
        self.assertEqual([(mask>>(2*j))&3 for j in range(6)],[3,3,0,0,3,3])
        u.close([(24,33)])
        u.receipt(frame(0,1))
        self.assertEqual(mask,u.decide(33))
        u.close([(25,33)])
        u.receipt(frame(24,1))
        self.assertEqual(u.decide(33),(1<<12)-1)
        u.close([(26,33)])
        self.assertEqual(u.raw[33],[2,0])
        self.assertEqual(u.invoice()[:7],[3,3,20,2,1,3,6])

    def test_unavailable_or_bad(self):
        u=ready(False)
        with self.assertRaises(ValueError):
            u.receipt(frame(0,1))
        u.receipt(b"\0")
        self.assertEqual(u.decide(33),0)
        u.close([])
        for bad in (frame(24,1),frame(0,1,1500),frame(LANE,1),frame(1,2),b"\0"):
            with self.assertRaises(ValueError):
                ready().receipt(bad)

    def test_binding_and_lane_carry(self):
        u=ready()
        u.receipt(frame(0,0))
        u.decide(33)
        u.close([(24,33)])
        with self.assertRaises(ValueError):
            u.receipt(frame(24,1,34))
        u=Client((0,0,12),True)
        u.receipt(b"\0")
        u.close([(t*LANE+j,33) for t in range(3) for j in range(24)])
        u.receipt(bytes([12])+b"".join(pack("<HBH",2*LANE+j,0,33) for j in range(12)))
        self.assertEqual(u.decide(33),0)
        self.assertEqual(u.current[33],[0,12,12<<20])
