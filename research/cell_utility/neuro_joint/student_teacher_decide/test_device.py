from unittest import TestCase

from . import device as d

np=d.np


class Device(TestCase):
    def test_all_pairs(self):
        peers=np.repeat(np.arange(19600,dtype=np.uint16),4)
        own=np.tile(np.arange(4,dtype=np.uint8),19600)
        keys=d.a.states(47)
        known=[d.a.l.rank([n+int(i==k) for i,n in enumerate(row)]) for row in keys for k in range(4)]
        selected=d.t.encode(range(1,d.a.N,7))
        with d.compiled() as (kernel,receipt):
            ids,flags=d.apply(kernel,peers,own,selected)
            self.assertEqual(ids.tolist(),known)
            self.assertEqual(flags.tolist(),[int(j%7==1) for j in known])
            for packet in (selected[:-1],selected[:-1]+bytes([2])):
                self.assertRaises(ArithmeticError,d.apply,kernel,peers,own,packet)
            for key,tag in ((19600,0),(0,4)):
                self.assertRaises(ArithmeticError,d.apply,kernel,np.array([key],dtype=np.uint16),
                                  np.array([tag],dtype=np.uint8),selected)
