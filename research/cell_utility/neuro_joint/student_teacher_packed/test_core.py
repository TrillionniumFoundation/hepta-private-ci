from unittest import TestCase

from . import core as c


class TestRanking(TestCase):
    def test_layout(self):
        self.assertEqual(c.packet(False,True,(4,8,1)),bytes((75,24)))
        self.assertEqual(c.unpack(bytes((75,24))),(False,True,(4,8,1)))
        for msg in (b"",bytes([3]),bytes([3,0,0]),bytes([0,0]),bytes([1,2]),bytes([2,16])):
            self.assertIsNone(c.unpack(msg))

    def test_ties(self):
        for mode in (True,False):
            for n in (1,2,3):
                self.assertEqual(c.reference(c.packet(False,mode,(0,)*n)),bytes(8))
        self.assertEqual(c.reference(c.packet(True,False,(1,1))),bytes([3,1,1,0,2,0,0,0]))
        self.assertEqual(c.reference(c.packet(True,True,(15,15,15))),bytes([6,4,4,4,6,6,6,7]))
        self.assertEqual(c.reference(c.packet(False,True,(0,8)))[0],1)
        self.assertEqual(c.reference(c.packet(False,False,(0,8)))[0],0)

    def test_width(self):
        with self.assertRaises(ArithmeticError):
            c.packet(False,False,(True,))
        with self.assertRaises(ArithmeticError):
            c.packet(True,True,(16,0,0))
        with self.assertRaises(ArithmeticError):
            c.packet(True,False,(0,)*4)
