from itertools import product
from types import SimpleNamespace
import unittest

from . import cell,train as t


class Teacher(unittest.TestCase):
    def test_encode(self):
        for pattern in product((-1,0,1),repeat=4):
            self.assertEqual(cell.unpack(cell.serialize(pattern)),pattern)
        with self.assertRaises(ValueError):
            cell.unpack(bytes([81]))

    def test_cues(self):
        self.assertEqual(t.mask("return returns CANCEL cancel, change"),11)
        self.assertEqual(t.mask("unreturned"),0)
        bag=[(1,1),(8,-1),(9,1),(2,0)]
        self.assertEqual(t.vector(bag),(2,0,0,0))

    def test_label(self):
        a=SimpleNamespace(pending=True,delivered=False)
        b=SimpleNamespace(pending=False,delivered=True)
        ep=SimpleNamespace(steps=[SimpleNamespace(seen=(a,b))],target=(0,1))
        self.assertEqual(t.orientation(ep),0)
        ep.target=(0,)
        self.assertEqual(t.orientation(ep),1)
        ep.target=(1,)
        self.assertEqual(t.orientation(ep),-1)
        ep.target=(0,2)
        self.assertEqual(t.orientation(ep),0)

    def test_worker(self):
        raw=b"".join(cell.packet(10,1) for _ in range(22))
        self.assertEqual(cell.train(raw),bytes([0,22,0,22]))
