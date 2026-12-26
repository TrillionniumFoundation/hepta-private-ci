from itertools import combinations
from unittest import TestCase
from ..direct_flight_meter.codec import narrow,BASE
from ..direct_flight_half.test_half import EDGES
from .codec import ranks,restore,pack,unpack,frame,decode


KEYS = tuple(range(32))


class Windows(TestCase):
    def test_subsets(self):
        for k in (1,2,3,30,31,32):
            for positions in combinations(KEYS,k):
                self.assertEqual(restore(k,ranks(positions)),positions)

    def test_prices(self):
        for k in range(1,33):
            for amount in (0,4,4092,4095,4096,16380,65535,3):
                data = {i:amount for i in KEYS[-k:]}
                raw = pack(data,KEYS)
                self.assertEqual(unpack(raw,KEYS),(data,len(raw)))
                self.assertLessEqual(len(raw),len(narrow(data)))
                with self.assertRaises(ValueError):
                    unpack(raw[:-1],KEYS)
        self.assertEqual(len(pack({1:400},KEYS)),3)
        self.assertEqual(len(pack({1:401},KEYS)),4)
        with self.assertRaises(ValueError):
            pack({32:100},KEYS)
        with self.assertRaises(ValueError):
            pack({2:65536},KEYS)
        with self.assertRaises(ValueError):
            unpack(bytes([BASE+2,0,0,5]),KEYS)
        with self.assertRaises(ValueError):
            unpack(bytes([BASE+3,10])+bytes(4),KEYS)

    def test_frames(self):
        a = (0,0,3,300,35,100)
        b = (1,1,3,3000,400,16380)
        for up,parts,reply in ((True,(),{}),(True,(a,),{}),(True,(b,),{}),
                               (True,(a,),{4:9000}),(False,(a,b),{}),(False,(),{})):
            for full in ({},{0:0},{1:7},{7:65432,29:99},{8:88,11:9,17:500}):
                for mask in (0,1,1<<383):
                    raw = frame(1,EDGES,up,parts,reply,full,mask,KEYS)
                    self.assertEqual(decode(1,EDGES,up,raw,KEYS),(parts,reply,full,mask))
                    with self.assertRaises(ValueError):
                        decode(1,EDGES,up,raw[:-1],KEYS)

    def test_wrong_clock(self):
        raw = frame(1,EDGES,True,(),{},{0:205},0,KEYS)
        self.assertEqual(decode(1,EDGES,True,raw,range(3,35))[2],{3:205})
