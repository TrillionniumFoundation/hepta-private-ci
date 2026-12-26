from unittest import TestCase

from . import train as t


class Design(TestCase):
    def test_group(self):
        for name in t.CONDITIONS:
            example = t.design("unit",name,0)
            self.assertEqual(t.design("unit",name,0),example)
            law,membership,uniform = example
            self.assertEqual(sorted(uniform),list(range(48)))
            self.assertEqual(sorted(membership),[i//16 for i in range(48)])
            for j in range(3):
                same = set(row for row,k in zip(law,membership,strict=True) if k==j)
                self.assertEqual(len(same)==1,name==t.COHERENT)
            self.assertNotEqual(t.binding(*example),t.binding(*t.design("unit",name,1)))
            self.assertNotEqual(t.binding(*example),t.binding(*t.design("other",name,0)))

    def test_generator(self):
        draws = [t.generator("test",t.COHERENT,0,k,j).getrandbits(64)
                 for k in ("network","random","teacher","events","law") for j in range(48)]
        self.assertEqual(len(set(draws)),5*48)
        self.assertRaises(ArithmeticError,t.generator,"test","bogus",0,"law")
        self.assertRaises(ArithmeticError,t.generator,"test",t.MIXED,16,"events")
