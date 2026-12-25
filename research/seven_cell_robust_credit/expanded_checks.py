"""Bundle-specific checks for the expanded offline replay."""
from itertools import product
import os
from pathlib import Path
import random
import tempfile
import unittest

import numpy as np

from expanded_set import ARITIES, Expanded, LOCK, check_b, read
from finite import verify_guard
from transfer import OFFSET
from veto import FULL


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["EXPANDED_SET"])
        cls.api = Expanded(cls.root)

    @classmethod
    def tearDownClass(cls):
        for fd in cls.api.owned:
            os.close(fd)

    def test_previous_set_with_wrong_manifest(self):
        with tempfile.TemporaryDirectory() as out:
            from circuit import HERE
            path = Path(out)
            (path/"manifest.json").write_bytes((HERE/"artifact_lock.json").read_bytes())
            with self.assertRaisesRegex(ValueError,"manifest"):
                Expanded(path)

    def test_current_set(self):
        self.assertEqual(read(LOCK)["arguments_u64"],ARITIES)
        self.assertEqual(set(ARITIES),set(self.api.ops))
        self.assertEqual(len(self.api.owned),12)

    def test_guard(self):
        self.assertEqual(verify_guard(self.api.ops["finite_guard"]),315846)

    def test_both_words(self):
        for p,q in product((0,1,7,FULL-1,FULL,0xAAAA5555,0x5555AAAA),repeat=2):
            self.assertEqual(self.api.call("paired_gate",p,q), ((p|q)<<32)+(p&q))
        for p,q in ((FULL+1,0),(0,2**64-1)):
            with self.assertRaisesRegex(ValueError,"invalid pair"):
                self.api.call("paired_gate",p,q)

    def test_zero_credit(self):
        for s,t,n,w in product((-1,0,1),(-8,8,16),(0,4096),(0,8,4096)):
            ask = self.api.call("pool_credit",s+OFFSET,t+OFFSET,n,w)
            self.assertEqual(ask, int(s*(n+8)+w*(t-8)>0))

    def test_never_uses_packed_b_to_propose(self):
        # If the B memory were passed to the selector, this object could
        # neither be converted to an integer nor used as a table.
        counts = np.zeros((3,32,5),dtype=np.int64)
        packed = [[0]*32,object()]
        m,t = check_b(self.api,packed,counts,random.Random(9))
        self.assertEqual(m[0],m[2])
        self.assertEqual(t["adopted"],0)
        self.assertEqual(t["b_nonempty"],0)

    def test_synthetic_hold_and_release(self):
        # Force an A threshold at vote=2, one poorly performing subgroup
        # at vote=1. In B make the subgroup weak, then useful.
        tab = np.zeros((3,32,5),dtype=np.int64)
        tab[0,4] = [4,0,4,4,4]
        tab[0,8] = [20,20,0,0,20]
        first = [int(n+(w<<16)+(l<<32)+(d<<48)) for n,w,l,_,d in tab[0]]
        for row,adopt in (([8,0,8,8,8],1),([8,8,0,0,8],0)):
            tab[1,4] = row
            (a,b,c),audit = check_b(self.api,[first,object()],tab,random.Random(9))
            self.assertNotEqual(a,b)
            self.assertEqual(audit["adopted"],adopt)
            self.assertEqual(c,b if adopt else a)
            self.assertEqual(audit["changed"],8)
            self.assertLessEqual(audit["inspected"],8)


if __name__=="__main__":
    unittest.main()
