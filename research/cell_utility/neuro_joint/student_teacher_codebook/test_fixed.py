from unittest import TestCase
import ctypes

from . import measure as m

d,native=m.d,m.native


class Fixed(TestCase):
    def test_shapes(self):
        rows=[[d.SHAPES[0]]*132,[d.SHAPES[-1]]*132,[d.SHAPES[j%84] for j in range(132)],
              [d.SHAPES[(3*j*j+7*j+19)%84] for j in range(132)]]
        with m.compiled() as (kernel,_,_):
            for states in rows:
                for z in (0,1,95):
                    self.assertEqual(native.histograms(kernel,states,z,1),[d.counts(states,z)])
            self.assertRaises(ArithmeticError,native.histograms,kernel,rows[-1][1:])
            bad=[(0,2,2,3)]+rows[0][1:]
            self.assertRaises(ArithmeticError,native.histograms,kernel,bad)
            source=(ctypes.c_uint8*528)()
            result=(ctypes.c_uint64*264)()
            for shape,start,count,length in ((528,0,1,264),(529,0,1,264),(528,-1,1,264),
                                            (528,95,2,264),(528,0,0,264),(528,0,1,263)):
                self.assertNotEqual(kernel(source,shape,start,count,result,length),0)
