from unittest import TestCase
import struct
import numpy as np
from .native import frame,read
from .fit import stats


class Wire(TestCase):
    def test_decode(self):
        h=np.array([[1.,-1.,1/4096]+[0.]*45+[1.],[-1.,0.,0.]+[.5]*45+[1.]])
        y=np.array([0,9])
        a,b=stats(h,y)
        ordered=[v for i in range(49) for v in [*(a[i,i:]*2**24),*(b[i]*2**12)]]
        raw=struct.pack("<1715q",*map(int,ordered))
        g,c=read(raw,2)
        np.testing.assert_array_equal(a,g)
        np.testing.assert_array_equal(b,c)
        with self.assertRaises(ValueError):
            read(raw,3)
        with self.assertRaises(ValueError):
            read(raw+b"\0"*8,2)
        packet=frame(h,y)
        self.assertEqual(packet[:8],b"HGM1\2\0\0\0")
        self.assertEqual(struct.unpack("<3H",packet[8:14]),(8192,0,4097))
        self.assertEqual(len(packet),208)
        self.assertEqual(struct.unpack("<HH",packet[-4:]),(8192,9))

    def test_off_grid(self):
        x=np.ones((2,49))
        for v in [1.2,1/8192,-2.,np.nan]:
            x[0,0]=v
            with self.assertRaises(ValueError):
                frame(x,[0,1])
