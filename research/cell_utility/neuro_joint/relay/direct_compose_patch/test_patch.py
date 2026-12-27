import unittest
import json
from itertools import product
from prefix import encoded
from .codec import compact,Reader,restore,edit,Index,packet,expand,MODES,handshake,deliver
from .timing import threshold


class Test(unittest.TestCase):
    def setUp(self):
        self.baseline = {"a":{"k":{"x":1,"y":[1,2,3],"z":False}}}
        self.index = Index(self.baseline)
        records = (("a","k",json.dumps({"x":True,"y":[2,2,-0.0],"v":None},sort_keys=True)),
                    ("a","new",json.dumps({"x":"object"})))
        self.raw = encoded(records)

    def test_integers(self):
        for n in (0,1,127,128,255,256,16383,16384,2**32-1):
            r = Reader(compact(n))
            self.assertEqual(r.number(),n)
            self.assertEqual(r.pos,len(r.data))
        for bad in (b"",bytes([128]),bytes([128,0]),bytes([255]*5)):
            with self.assertRaises(ValueError):
                Reader(bad).number()

    def test_literals(self):
        atoms = (0.0,-0.0,0,False,1,True,None,"b","你好",[2,1,1],[],{},[1,2],[1,2,1],
                 dict(a=[1],b=0),dict(a=[],d=1),dict(a={"b":True}))
        for a,b in product(atoms,repeat=2):
            r = Reader(edit(a,b))
            self.assertEqual(encoded(restore(r,a)),encoded(b))
            self.assertEqual(r.pos,len(r.data))

    def test_codec(self):
        before = encoded(self.baseline)
        for mode in MODES:
            for raw in (b"[]",self.raw):
                packet_bytes = packet(raw,self.index,mode)
                self.assertEqual(expand(packet_bytes,self.index,mode,len(raw)),raw)
                with self.assertRaises(ValueError):
                    expand(packet_bytes[:-1],self.index,mode,len(raw))
        self.assertEqual(encoded(self.baseline),before)
        with self.assertRaises(ValueError):
            self.index.decode(self.index.encode(self.raw)+b"x")

    def test_fallback(self):
        matched = (1,1)
        for mode in MODES:
            self.assertEqual(handshake(matched,matched,False,mode),("raw",5))
            self.assertEqual(handshake(matched,(2,1),True,mode),(None,5))
            self.assertEqual(handshake(matched,(1,2),True,mode),(None,5))
            a,cost,attempts = deliver(self.raw,self.index,self.index,mode,("truncated",))
            self.assertTrue(a)
            self.assertEqual(attempts,2)
            self.assertEqual(cost,len(packet(self.raw,self.index,mode))+len(self.raw)+2)
            a,_,attempts = deliver(self.raw,self.index,self.index,mode,("marked_mismatch","truncated"))
            self.assertFalse(a)
            self.assertEqual(attempts,2)
        with self.assertRaises(ValueError):
            expand(packet(self.raw,self.index,"patch"),None,"patch",len(self.raw))

    def test_rates(self):
        self.assertEqual(threshold(1,1000)["bytes_per_second"],1000000)
        self.assertEqual(threshold(0,1)["status"],"no_byte_saving")
        self.assertEqual(threshold(1,0)["status"],"no_cpu_penalty")
