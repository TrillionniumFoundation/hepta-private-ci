import unittest

import numpy as np

from bridge_native import BOUND, LIMIT, domain, encode, host, source


class BridgeNative(unittest.TestCase):
    def setUp(self):
        self.w = np.zeros((2,24),np.int64)
        self.w[0,[0,-1]] = [1,-1]
        self.w[1,[0,-1]] = [-1,1]
        self.x = np.zeros((4,24),np.int64)
        self.x[2:,0]=1
        self.x[:,-1]=1
        self.ids = np.array([0,1,0,1],np.uint8)

    def test_wire(self):
        packet = encode(1,self.w,self.ids,self.x)
        self.assertEqual(packet[:5],b"BRG1\x01")
        np.testing.assert_array_equal(np.frombuffer(packet[5:197],"<u4"),(self.w+BOUND).ravel())
        self.assertEqual(packet[197:], bytes([0,0,0,128,1,0,0,128,0,1,0,128,1,1,0,128]))
        self.assertEqual(host(1,self.w,self.ids,self.x),bytes([0,3,0,2]))

    def test_shape(self):
        for d,w,t,x in ((3,self.w,self.ids,self.x),(1,self.w[:1],self.ids,self.x),
                        (1,self.w,self.ids[:1],self.x),(1,self.w,self.ids,self.x*2),
                        (1,self.w,self.ids+2,self.x),(1,self.w+BOUND,self.ids,self.x)):
            with self.assertRaises(ValueError):
                encode(d,w,t,x)
        with self.assertRaises(ValueError):
            encode(1,self.w,np.zeros(LIMIT+1,np.uint8),np.ones((LIMIT+1,24),np.int64))

    def test_schema(self):
        self.assertEqual([domain(s) for s in ("airline","retail","mms_issue","service_issue")],[0,1,2,2])
        with self.assertRaises(ValueError):
            domain("other")
        self.assertTrue(source(24).startswith(b"hia-asm.v1 "))
