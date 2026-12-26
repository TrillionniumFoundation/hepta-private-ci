from unittest import TestCase
from . import verify as a


class Convolution(TestCase):
    def test_cover(self):
        dx=a.np.array([4,2,0],dtype=a.np.int32)
        kernel=a.np.array([[a.S//8,a.S//4,a.S//2,3]]*12,dtype=a.np.uint64)
        values=a.np.array([0,1,10,17,32,a.S,13],dtype=a.np.uint64)
        with a.compiled() as (fn,_):
            out=fn(3,dx,kernel,values)
            raw=values.tolist()
            exact=[-((-(raw[j+4]+2*raw[j+2]+4*raw[j]))//8)+3 for j in range(3)]
            self.assertEqual(out.tolist(),exact)
