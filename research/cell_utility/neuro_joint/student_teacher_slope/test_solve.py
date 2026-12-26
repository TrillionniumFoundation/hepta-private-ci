from fractions import Fraction as Q
import random
import struct
from unittest import TestCase
from . import solve as s


class Envelope(TestCase):
    def test_hull(self):
        prng=random.Random(732)
        for n in (2,5,11,37,89,200):
            for _ in range(5):
                lines=[(prng.randint(-25,10),prng.randrange(100),1,0) for i in range(n)]
                points,winners=s.envelope(lines)
                s.verify(lines,points,winners)
                expected=s.old.hull(lines)
                self.assertEqual([[str(x),j] for x,j in points],expected["points"])
                self.assertEqual(winners,expected["between"])

    def test_contact(self):
        lines=[(-1,2,1,0),(-2,4,1,0),(0,0,1,0),(-4,8,1,0)]
        self.assertEqual(s.envelope(lines),([(Q(0),2),(Q(1,2),0),(Q(1),3)],[2,3]))

    def test_reduction(self):
        probs=[(0,0),(0,1),(0,33),(7,19),(30,33),(1,1)]
        binary=b"".join(struct.pack("<QQ",*v) for v in probs)
        for scores in ((-1,0,3),(-4,-10,2),(-2,-2,-1),(2,0,3),(3,5,1)):
            terms=[(n,i) for i,n in enumerate(scores)]
            actual=list(s.reduce(terms,binary))
            expected=[min((v*mass[int(v<0)],i) for v,i in terms) for mass in probs]
            self.assertEqual(actual,expected)

    def test_tags(self):
        self.assertEqual([s.label(i) for i in (0,255,256,2397,34511)],["M0","M255","T-1605","T-1605@-8","T535@7"])
