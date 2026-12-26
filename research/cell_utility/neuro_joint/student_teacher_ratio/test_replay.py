from unittest import TestCase
from . import replay as r


class Bins(TestCase):
    def test_cuts(self):
        edges=[-1070,-200,-100,0,100,200,1069]
        keys=[0,1,870,871,1070,1071,2139,2140]
        result=r.classify(keys,edges)
        self.assertEqual([result[k] for k in keys],[0,1,1,2,3,4,6,7])
        self.assertEqual(r.index_pair(871,2140,result,list(range(64))),23)
        self.assertEqual(r.index_pair(2140,871,result,list(range(64))),58)


    def test_negative(self):
        x=r.prior.possible(4096,-1860,450,[-5560,31324])
        for value in (-5560,31324):
            self.assertEqual(sum(int(y>=value) for y in [j*450-(4096-j)*1860 for j in x]),4 if value<0 else 2)

    def test_payload(self):
        labels=r.audit.read("fit")
        expected=r.audit.read("../student_teacher_separate/fit")["cuts"]
        blob=bytes.fromhex(labels["packet"])
        self.assertEqual(r.edges(blob,labels["score"]),expected)
        for bad in (blob[:-1],b"\x01"+blob[1:],blob[:-1]+bytes([blob[-1]^1])):
            with self.assertRaises(ArithmeticError):
                r.edges(bad,labels["score"])
