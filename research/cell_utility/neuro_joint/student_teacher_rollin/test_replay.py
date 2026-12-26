from unittest import TestCase
from . import replay as r


class Bridge(TestCase):
    def test_construct(self):
        values=r.d.p.s.seed()["score"]
        for z in (2060,2061,16704,16705):
            x=r.construct(values,1625,z)
            self.assertEqual(len(x),1625)
            self.assertEqual(sum(values[j] for j in x),z)

    def test_ranks(self):
        self.assertEqual(r.rank(0,0,0),0)
        self.assertEqual(r.rank(47,47,47),19599)
        self.assertEqual(r.rank(48,48,48),20824)

    def test_choices(self):
        fit=r.d.read("../student_teacher_slope/results")
        for item in fit["stable"].values():
            self.assertTrue(set(r.d.g.FROZEN.values())<=set(item))
