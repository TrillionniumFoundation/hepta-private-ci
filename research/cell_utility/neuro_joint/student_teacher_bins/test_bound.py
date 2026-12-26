from unittest import TestCase
from . import bound as b


class Rebuild(TestCase):
    def setUp(self):
        self.data=b.c.read("../student_teacher_ratio/fit")

    def test_legacy(self):
        block=[[b.c.T//2]*4]*2
        reference=b.c.masses(block)
        test=b.create(block,self.data["labels"],self.data["choices"])
        self.assertTrue(all((a==w).all() for a,w in zip(reference,test)))

    def test_off_by_one(self):
        self.data["choices"][0][0]+=1
        with self.assertRaises(ArithmeticError):
            b.create([],self.data["labels"],self.data["choices"])
