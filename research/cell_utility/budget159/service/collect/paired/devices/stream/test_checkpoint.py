from unittest import TestCase
from math import comb
from .checkpoint import digit,expand,step,freeze,thaw
from .stream import request


class Checkpoint(TestCase):
    def test_valid(self):
        for n in list(range(15))+[70,8122,16384,28864,53440]:
            for full in (False,True):
                p=(n+1)*comb(n+3,3) if full else comb(n+2,2)
                for j in (range(p) if n<15 else [0,p//2,p-1]):
                    self.assertEqual(digit(expand(j,n,full),n,full),j)
        self.assertRaises(ValueError,digit,[1,4,2,3,2],7,False)

    def test_read(self):
        _,v=step(request(0,1,seed="da"*32),1,0,None)
        packet=freeze(v)
        self.assertEqual(v,thaw(1,1,packet))
        for bad in (packet[:-1],packet+b"a",packet[:36]+bytes([255])*(len(packet)-36)):
            self.assertRaises(ValueError,thaw,1,1,bad)
        self.assertRaises(ValueError,thaw,0,1,packet)
        self.assertRaises(ValueError,thaw,1,2,packet)
