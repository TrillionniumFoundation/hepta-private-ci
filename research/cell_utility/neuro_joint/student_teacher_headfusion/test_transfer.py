import unittest

import numpy as np

from . import transfer as t


class Socket(unittest.TestCase):
    def test_real_children(self):
        route=np.array([0,1]+[0,1]*216,dtype="u1")
        known=np.ones(2,dtype=np.int64)*36
        for kind in (0,1):
            payload=np.zeros((434,[85,t.w.SIZE][kind]),dtype=["<i4","<i2"][kind])
            payload[:,0]=np.arange(len(route))
            messages,bill,_=t.exchange(2,kind,route,payload)
            self.assertEqual(bill["frames"],870)
            self.assertEqual(bill["staging"],payload.nbytes)
            self.assertEqual(bill["transferred"],bill["cold"]["both"]+bill["step"]["both"]+32)
            self.assertEqual(t.decode(2,kind,route,messages,known),t.decode(2,kind,route,payload,known))
            self.assertEqual(bill["cold"]["frames"],4)
            self.assertEqual(bill["step"]["frames"],864)
