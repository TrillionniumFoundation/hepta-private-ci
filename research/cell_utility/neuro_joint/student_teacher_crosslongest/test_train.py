from types import SimpleNamespace
import unittest
from . import train as t


class Training(unittest.TestCase):
    def test_wire(self):
        keys = t.old.identifiers(SimpleNamespace(history=332,roles=bytes((0,3,1,32))))
        row = [(keys,2)]*8
        raw = t.encode(row)
        self.assertEqual(t.decode(raw),row)
        for broken in (raw[:-1],raw+b"x",raw[:-7],bytes(1)):
            with self.assertRaises(ArithmeticError):
                t.decode(broken)

    def test_merge(self):
        one = t.old.identifiers(SimpleNamespace(history=332,roles=bytes((0,3,1,32))))
        two = t.old.identifiers(SimpleNamespace(history=620,roles=bytes((0,4,1,32))))
        groups = [[(one,2)]*8,[(two,2)]*8,[(one,2)]*8]
        parts = [t.shard(row,i) for i,row in enumerate(groups)]
        _,maps = t.compile_rows(groups,parts,2)
        self.assertEqual(maps["retail"][0],{332:t.FOREIGN,620:t.LOCAL})
        self.assertEqual(maps["airline"][0],{332:t.TWO,620:t.FOREIGN})
