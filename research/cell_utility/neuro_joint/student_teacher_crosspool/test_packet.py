import unittest
from itertools import product
from . import packet as p


class Codec(unittest.TestCase):
    def test_packet(self):
        for i,x in product(range(4),p.SYMBOLS):
            self.assertEqual(p.receive(p.message(i,x)),(i,x))
        with self.assertRaises(ArithmeticError):
            p.step(13,-13)
        with self.assertRaises(ArithmeticError):
            p.receive(bytes([20]))

    def test_grid(self):
        for a,b in product((0,1,2,3,27,100000),repeat=2):
            if a+b==0:
                continue
            code=p.bucket(a,b)
            self.assertEqual(p.bucket(b,a),38-code)
            for signal in range(-9,10):
                left=a*3**max(0,signal)
                right=b*3**max(0,-signal)
                self.assertEqual(p.decide(code,signal),(left>right)-(left<right))

    def test_state(self):
        for z,k,mode in (((0,0,0,0),0,False),((0,0,-6,0),6,True),
                         ((13,-1,0,7),10,False),((-13,13,-13,13),4,False)):
            self.assertEqual(p.decode(p.encode(z,k,mode),k,mode),z)
        with self.assertRaises(ArithmeticError):
            p.encode((1,0,0,1),2,True)
        with self.assertRaises(ArithmeticError):
            p.decode(b"x",1,False)
