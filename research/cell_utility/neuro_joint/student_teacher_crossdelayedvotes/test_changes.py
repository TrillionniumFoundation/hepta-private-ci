from hashlib import sha256
from struct import pack
import unittest
import numpy as np
from .changes import regenerate,LANE


class Separation(unittest.TestCase):
    def test_opposite_source_votes(self):
        cold=[(LANE*t+i,10) for t in range(3) for i in range(24)]
        options=[(None,cold)]
        for pos,y,author in [(0,1,0),(1,0,1),(24,1,0)]:
            packet=[[b"",pack("<HBH",pos,y,10)],[b"",pack("<HBH",LANE+pos,1-y,10)],[b""]]
            options.append((packet,[(author*LANE+24+int(pos==24),10)]))
        # One strict containment, one new pure alert and no price change.
        record=[72,2,0,0,1,0,1,0,1,4,1,1,0,0,0,24]
        for yes in (0,1):
            digest=sha256()
            answer=np.array([0]*74+[yes])
            rows=regenerate(options,answer,(1,1,0),record,digest)
            self.assertEqual(rows,[[1,0,yes,0,5*yes-1],[0]*5])
            self.assertEqual(digest.digest(),sha256(bytes([1,1,0]+[4]*74+[5])).digest())
