import copy
import json
import unittest

from massive_bids import ROOT,ask,verify
from massive_bids_peer import SESSION,bid


class Bids(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads((ROOT/"massive_bids_log.json").read_bytes())

    def test_independent(self):
        v = verify(self.saved)
        self.assertEqual((v["native"],v["choices"],v["exits"]),(480,3304,4))
        self.assertEqual(v["rounds"][-1],[[1,1,1,3],6])
        self.assertEqual(v["requests"]+v["responses"],3162)

    def test_version_and_quorum(self):
        (_,_,p),rows = self.saved["packets"][0]
        for wrong in (rows[:3],rows[::-1],rows[:3]+[rows[1]],self.saved["packets"][1][1]):
            with self.assertRaises(ValueError):
                ask(p,0,wrong)
        for bad in ([SESSION,0,[0]*3],[SESSION,0,[-1]*4],["other",0,p],[SESSION,0,[True]*4]):
            with self.assertRaises(ValueError):
                bid(0,self.saved["init"][0]["table"],bad)

    def test_unmatched(self):
        clone = copy.deepcopy(self.saved)
        clone["installed"][1]["trace"][0][0] = 1
        with self.assertRaises(ValueError):
            verify(clone)
        clone = copy.deepcopy(self.saved)
        clone["packets"].pop()
        with self.assertRaises(ValueError):
            verify(clone)
