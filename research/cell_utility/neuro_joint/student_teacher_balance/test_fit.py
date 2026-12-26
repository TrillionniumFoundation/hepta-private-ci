from fractions import Fraction as Q
from unittest import TestCase
from . import fit as f


class Certificate(TestCase):
    def test_direct(self):
        entries=[-4095,-1025,-1,0,1,525,2048,4095]*8
        for step in (1024,16384):
            table=f.b.powers(entries,step)
            for j,(a,b) in zip(entries,table):
                value=Q(step+1,step)**j*f.b.L
                self.assertLessEqual(a,value)
                self.assertLessEqual(value,b)

    def test_family(self):
        point=f.b.STEPS
        for step in point:
            z=f.options([0.0]*64,step,2)
            self.assertEqual(z.shape,(64,5))
            self.assertEqual(z[0].tolist(),[-2,-1,0,1,2])

    def test_agreement(self):
        initial=f.read("../student_teacher_ratio/fit")
        model=dict(initial,step=1024)
        u,v=f.b.expansion(model)
        for n in (16,256,1652,1653,4096):
            self.assertEqual(f.b.inspect(n,model),f.p.check_size(n,u,v))
