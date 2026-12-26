from unittest import TestCase

from . import envelope as e

b,d=e.b,e.d


class Enclosure(TestCase):
    def test_masses(self):
        flags=[(5*i)%11 for i in range(96)]
        exact=d.mixed(flags,11)
        scale=sum(exact[0])
        for h in (8,32,96):
            mat,deficit=b.law(flags,11,h)
            for row,low,err in zip(exact,mat,deficit,strict=True):
                for mass,lower in zip(row,low,strict=True):
                    self.assertLessEqual(lower*scale,mass<<h)
                    self.assertLessEqual(mass<<h,(lower+err)*scale)
        self.assertRaises(ArithmeticError,b.law,flags,9,64)
        self.assertRaises(ArithmeticError,b.law,flags,12,512)

    def test_normalization(self):
        first=[1]*96
        zeros=[0]*96
        self.assertIsNone(b.column(first,zeros,zeros,zeros))
        self.assertEqual(b.column(first,zeros,first,zeros),[b.ONE]*96)
        self.assertEqual(b.column(first,first,first,first),[None]*96)
        one=[4]+[1]*95
        result=b.column(one,zeros,first,zeros)
        self.assertEqual(result,[b.ONE]+[b.ONE//4]*95)
        self.assertRaises(ArithmeticError,b.encode,[(0,1,1)]*96,[b.ONE//4]*4608)
        self.assertRaises(ArithmeticError,b.decode,[1]*96,[(1,1,1)]*96,vars(d),"00"*32)

    def test_forced_fallback(self):
        import hashlib
        flags=list(range(96))
        tails=[(0,0,0)]+[(2,3,4)]*95
        funcs=dict(DEN=100,restore=lambda a,t:b"exact")
        saved=hashlib.sha256(b"exact").hexdigest()
        frame,_,name=b.decode(flags,tails,funcs,saved,levels=(1,))
        self.assertEqual((frame,name),(b"exact","fallback"))
        self.assertRaises(ArithmeticError,b.decode,flags,tails,funcs,"00"*32,"bounded",(1,))
