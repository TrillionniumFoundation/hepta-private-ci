"""Unit tests for independent transcript and error handling."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from qpair import Q,SIGN,exact,pack_result
from verify_pair import OUT,verify


class Pair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((OUT/'RUN.json').read_text())

    def test_transcript(self):
        self.assertEqual(verify(self.data),json.loads((OUT/'CHECK.json').read_text()))

    def test_drift(self):
        for name,key in [('trial','transcript'),('combined','transcript'),('trial','counts'),('combined','status')]:
            data=deepcopy(self.data)
            data[name][key]=None
            with self.assertRaises(ValueError):
                verify(data)

    def test_capture(self):
        data=deepcopy(self.data)
        data['vm_only'][0]['tick']-=1
        with self.assertRaisesRegex(ValueError,'VM stops'):
            verify(data)

    def test_ties(self):
        for x in range(-13,14):
            for d in [-1,0,1]:
                w=[Q//2+d,Q//2-10-d]+[1]*10
                code,(total,rounded)=exact(w,[x+1]+[x]*11)
                self.assertEqual((code,total),(0,x*Q+Q//2+d))
                self.assertEqual(rounded,x+int(d>0 or (d==0 and x%2)))

    def test_extremes(self):
        w=[Q-11]+[1]*11
        self.assertEqual(pack_result(exact(w,[-SIGN]*12)[1]),bytes(48))
        self.assertEqual(exact(w,[SIGN]*12),(0,(SIGN*Q,SIGN)))
        self.assertEqual(exact(w,[SIGN+1]*12),(2,None))
        self.assertEqual(exact(w[1:],[0]*12),(1,None))
        self.assertEqual(exact([1]*12,[0]*12),(3,None))
        self.assertEqual(pack_result(None),bytes([172])*48)


if __name__=='__main__':
    unittest.main()
