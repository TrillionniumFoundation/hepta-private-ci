from unittest import TestCase

import numpy as np

from ......model import initialize
from .protocol import (ABSTAIN,conditional_cap,packet_ceiling,packed,reserve,run,selected,
                       status_frame,status_read)


class Protocol(TestCase):
    def test_budget(self):
        for n in (1,2,4,7,8,9,15,127,256,511,512):
            for q in (0,35,38,40,48,64,140,352,367):
                base,m = reserve(n,q*n)
                if m<0:
                    self.assertLess(q*n,base)
                else:
                    self.assertLessEqual(packet_ceiling(n,m,0),n*q)
                    if m<n:
                        self.assertGreater(packet_ceiling(n,m+1,0),n*q)
        self.assertEqual(conditional_cap(512,1,1,.001),packet_ceiling(512,512,512))
        with self.assertRaises(ValueError):
            packet_ceiling(512,4,7)

    def test_status(self):
        v = np.array([1,0,2,2,1,0,1,2,0])
        np.testing.assert_array_equal(status_read(status_frame(v),len(v)),v)
        np.testing.assert_array_equal(selected(packed(v==2),len(v)),v==2)
        for raw in (bytes([3]),bytes([4]),b''):
            with self.assertRaises(ValueError):
                status_read(raw,1)

    def test_ambiguous(self):
        p = initialize(12,2,True,dtype=np.float64)
        x = np.zeros((8,512,5))
        for q in (35,38,40,48,64,140,360):
            status,record = run(x,np.ones(8),p,q*512)
            self.assertLessEqual(record["debit"],q*512)
            self.assertTrue(np.isin(status,[0,ABSTAIN]).all())
            if q==35:
                self.assertFalse(record["accepted"])
            if q>=360:
                self.assertTrue((status==0).all())
            if record["accepted"]:
                self.assertEqual(np.count_nonzero(status==0),record["exact"])

    def test_empty_selection(self):
        p = initialize(33,2,True,dtype=np.float64)
        p["o"][:] = 100.
        y,ledger = run(np.zeros((8,317,5)),np.ones(8),p,40*317)
        self.assertTrue(np.all(y==1))
        self.assertEqual(ledger["debit"],packet_ceiling(317,0,0))
