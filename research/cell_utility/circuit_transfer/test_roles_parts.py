from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from roles_parts import HERE,entries,PIN


class TestParts(unittest.TestCase):
    def test_role_partition(self):
        y=np.array([0,0,2,1,1,2])
        old=np.array([1,0,2,3,0,2])
        new=np.array([0,1,1,1,1,0])
        group={"full":[(6,np.arange(6))],"tools":[(4,np.arange(2,6))],"reply":[(2,np.arange(2))]}
        role=np.arange(6)%2
        a,b=[entries(y,new,role==r,group,old,new) for r in (0,1)]
        self.assertEqual(a["vs_flat"],[2,1,1,0])
        self.assertEqual(b["vs_flat"],[1,2,0,1])
        self.assertEqual(a["vs_learned"],[0]*4)
        self.assertEqual(b["binary"]+a["binary"],F(4,6))
        self.assertEqual(b["full"]+a["full"],F(1,2))
        self.assertEqual((a["tools"],b["tools"]),(F(1,4),F(1,4)))
        self.assertEqual((a["reply"],b["reply"]),(F(1,2),0))

    def test_manifest(self):
        idx=json.loads((HERE/"parts_index.json").read_bytes())
        self.assertEqual(idx["parent"],PIN)
        for f,d in dict(idx["files"],**{"roles_score.json":PIN,"roles_parts.py":idx["script"],
                                       "roles_lock.json":idx["lock"]}).items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),d)


if __name__=="__main__":
    unittest.main()
