import json
import unittest
from prefix import encoded
from .codec import Codec,MODES,FORMATS,agreement,schema,rewrite
from ..direct_compose_state.simulator import BaseModel


class Public(BaseModel):
    x: str
    score: int


class Test(unittest.TestCase):
    def setUp(self):
        book = schema(Public(x="hidden",score=2))
        self.assertEqual(book,encoded(["score","x"]))
        self.a,self.b = Codec(book),Codec(book)
        row = {"x":[1,-0.0,False,None,"ü","a","a"],"new":{"score":2,"1":"☀"}}
        self.data = encoded([("table","new",json.dumps(row,sort_keys=True))])

    def test_round_trip(self):
        for body in (self.data,b"[]"):
            for mode in MODES:
                packet = self.a.encode(body,mode)
                self.assertEqual(self.b.decode(packet,mode,len(body)),body)
                with self.assertRaises(ValueError):
                    self.b.decode(packet[:-1],mode,len(body))

    def test_mixed(self):
        lengths = [len(self.a.encode(self.data,k)) for k in FORMATS]
        value = self.a.encode(self.data,"mixed")
        self.assertEqual(len(value),min(lengths)+1)
        self.assertEqual(value[0],lengths.index(min(lengths)))

    def test_books(self):
        for mode in MODES:
            self.assertIsNone(agreement(mode,True,False))
            if mode.startswith("fields") or mode=="mixed":
                self.assertEqual(agreement(mode,False,True),"zlib")
        for value in ([1],["b","a"],["k","k"]):
            with self.assertRaises(ValueError):
                Codec(encoded(value))
        with self.assertRaises(ValueError):
            rewrite({4:"bad"},["x"],True)
        with self.assertRaises(ValueError):
            rewrite({0:1,"x":2},["x"],True)
        with self.assertRaises(ValueError):
            Codec().decode(self.a.encode(self.data,"fields_plain"),"fields_plain",len(self.data))
