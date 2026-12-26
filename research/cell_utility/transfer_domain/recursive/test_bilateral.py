from pathlib import Path
import json
import unittest

import numpy as np

from .support import experts,apply,train


class Support(unittest.TestCase):
    def test_empty_branch(self):
        anchor = np.eye(65,dtype=np.int64)[:10]
        old = np.zeros((65,2),dtype=np.int64)
        empty = train(anchor[:0],old[:0],anchor,old)
        z = np.eye(65,dtype=np.int64)[10:12]
        arms = apply(z,old,np.eye(65,dtype=np.int64),np.zeros((65,1),dtype=np.int64),
                     old+1,set(),[empty,empty],[empty,empty])
        for k in ("success","plain","hybrid","only","all"):
            self.assertTrue((arms[k][0]==0).all())
            self.assertFalse(arms[k][1].any())

    def test_supported_switch(self):
        anchor = np.eye(65,dtype=np.int64)[:23]
        old = np.zeros((65,2),dtype=np.int64)
        x = np.eye(65,dtype=np.int64)[22:25]
        y = np.eye(2,dtype=np.int64)[[0,1,1]]
        fit = experts(x[1:],y[1:],anchor,old)
        dest = np.eye(65,dtype=np.int64)[:,24:]
        arms = apply(x,old,np.eye(65,dtype=np.int64)[:,23:],dest,old+7,set(),fit,fit)
        self.assertEqual(arms["bilateral"][1].tolist(),[False,True,False])
        self.assertEqual(arms["success"][1].tolist(),[False,True,True])
        self.assertEqual(arms["success"][0].argmax(axis=1).tolist(),[0,1,1])

    def test_record(self):
        r = json.loads(Path(__file__).with_name("bilateral_results.json").read_bytes())
        self.assertEqual(r["audit"]["anchor_no_user"]+r["audit"]["new_no_user"],0)
        self.assertEqual(len(r["panels"]),16)
        for k,v in r["panels"].items():
            if "no-user" in k:
                self.assertEqual(v["rows"],v["bad_both"])
                self.assertEqual(v["scores"]["bilateral"]["routed"],0)
            self.assertEqual(v["missing_preserved"],0)
        self.assertEqual(r["counts"]["success"]["shifted"]["passed"],11)
        self.assertEqual(r["counts"]["success"]["previous"]["passed"],4)
