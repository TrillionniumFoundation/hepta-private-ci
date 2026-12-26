import unittest

import numpy as np

from . import guard as g


class Conservative(unittest.TestCase):
    def test_conflict(self):
        table=np.zeros((4,9),np.int64)
        table[:2,:4]=[[1,7,2,2],[2,0,2,3]]
        mass=np.array([20,10,0,0])
        self.assertEqual(g.select(table,mass,"safe"),3)
        self.assertEqual(g.select(table,mass,"strict"),3)
        self.assertEqual(g.select(table,mass,"common"),1)
        table[:,3]=0
        self.assertEqual(g.select(table,mass,"safe"),2)
        self.assertEqual(g.select(table,mass,"strict"),0)

    def test_codec(self):
        actions={b"\x03\x11":4,b"\x00\x23":8}
        raw=g.serialize(1,"strict",actions)
        self.assertEqual(len(raw),16)
        self.assertEqual(g.unpack(raw,1,"strict"),actions)
        self.assertEqual(g.unpack(raw,1,"strict").get(b"\x01\x00",0),0)
        for changed in (raw[:-1],raw+b"x",raw[:-1]+b"\x00"):
            with self.assertRaises(ValueError):
                g.unpack(changed,1,"strict")

    def test_anon(self):
        x=np.zeros((7,85),np.uint8)
        first=g.keys(x,(4,1,2,1,2,5,6,2,2))
        next_key=g.keys(x,(6,1,2,1,2,5,4,2,2))
        other=g.keys(x,(6,1,2,1,5,5,4,2,2))
        self.assertEqual(first[:3],next_key[:3])
        self.assertNotEqual(first[3],next_key[3])
        self.assertEqual(first[:2],other[:2])
        self.assertNotEqual(first[2],other[2])

    def test_no_switch(self):
        x=np.zeros((3,9),np.int64)
        masses=np.ones((3,4,8),np.int64)
        row,frames=g.describe([bytes([i]) for i in range(3)],x,masses,0)
        for v in row["methods"].values():
            self.assertEqual(v["changed_codes"],0)
            self.assertIsNone(v["minimum"])
