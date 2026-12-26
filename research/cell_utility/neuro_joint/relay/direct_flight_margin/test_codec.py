from itertools import product
from unittest import TestCase
from .codec import step,partition,margin,reached,counts,width,receive
from .verify import certify,counterexample,exercise


def vector(m,r):
    out = []
    for sequence in product(range(3),repeat=r):
        value = m
        for z in sequence:
            out.append(value>0)
            value = step(value,z)
    return out


class Codec(TestCase):
    def test_exact(self):
        for h in range(1,8):
            certify(h)
            for j in range(h):
                states = reached(j)
                classes = partition(j,h-j)
                table = {m:vector(m,h-j) for m in states}
                for a,b in product(states,repeat=2):
                    self.assertEqual(classes[a]==classes[b],table[a]==table[b])

    def test_readout(self):
        states = {(0,0)}
        for j in range(12):
            self.assertEqual(set(counts(j)),states)
            new = set(states)
            for s,f in states:
                if margin(s,f)>0:
                    new.update(((s+1,f),(s,f+1)))
            states = new

    def test_field(self):
        self.assertEqual(width(128),1)
        self.assertEqual(width(129),2)
        self.assertEqual(exercise(128),256)
        self.assertEqual(exercise(129,True),258)
        with self.assertRaises(ValueError):
            receive(bytes([255]),127)

    def test_scope(self):
        result = counterexample()
        self.assertEqual(result["extension"],[[1,5],[5,9],[9,13],[0,2]])
        self.assertEqual(result["mismatched_stage"],"01")
