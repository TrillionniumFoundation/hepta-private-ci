"""All synthetic invariants except the native deployments and compiler build."""
import copy
import json
import os
from pathlib import Path
import unittest

from four_audit import one_head
from four_input import CONTROL,packets
from four_sum import Four,INPUT,OUTPUT,exercise,reference
from four_worker import Q,eligible,validate
from native_life import exact
from open_decoder import BASE


class TestFour(unittest.TestCase):
    def setUp(self):
        self.p = packets(CONTROL)

    def test_frames(self):
        for item in self.p:
            validate(item)
            self.assertEqual(item["words"][116:],[1]*26)
        for key in range(6):
            v = copy.deepcopy(self.p[0])
            if key==0:
                v["words"][1] = 0
            elif key==1:
                v["words"][0] = (1<<63)+1
            elif key==2:
                v["train"]["script"].append([0,0])
            elif key==3:
                v["train"]["script"][1] = [1,4]
            elif key==4:
                v["view"] = True
            elif key==5:
                v["train"]["script"][1] = [True,0]
            with self.assertRaises(ValueError):
                validate(v)

    def test_projection(self):
        for p in self.p:
            v = p["words"]
            for name in CONTROL:
                pairs = p["train"][name]
                for j in range(4):
                    for step in range(1,8):
                        labels = ([s or q for s,q in pairs[:16*step]] if step<5 else
                                  [q for s,q in pairs] if step==5 else [])
                        w,num,_ = one_head(v,labels,j)
                        self.assertEqual(w,exact(eligible(v,pairs,j,step)))
                        self.assertEqual(w[0],0)
                        self.assertLessEqual(sum(map(abs,w)),Q)
                    self.assertEqual(w,[0]*65)

    def test_results(self):
        observed = json.loads((BASE/"four_controls.json").read_bytes())
        sdk = json.loads((BASE/"four_sdk_controls.json").read_bytes())
        self.assertEqual(observed["plans"],sdk["plans"])
        self.assertEqual(set(sdk["runs"]),set(CONTROL))
        for k,v in sdk["runs"].items():
            r = observed["runs"][k]
            self.assertEqual(sum(a["calls"] for a in r["audits"]),4768)
            for stage,counts in v.items():
                stats = r["domains"][stage]
                self.assertEqual(stats["coverage"][-1][:3],counts)
                self.assertEqual(len(stats["gains"]),32)
                self.assertLessEqual(stats["peak"],3)
        self.assertEqual(observed["runs"]["gold"]["domains"]["test"],
                         observed["runs"]["script"]["domains"]["test"])
        self.assertEqual(observed["runs"]["single"]["domains"]["test"],
                         observed["runs"]["script"]["domains"]["withdraw"])

    def test_fixed_frame(self):
        tied = INPUT.pack(*([Q]*16))
        self.assertEqual(reference(tied,40,0),(0,OUTPUT.pack(*([4*Q]*4),0)))
        self.assertEqual(reference(tied[:127],40,0),(1,b""))
        self.assertEqual(reference(tied,39,0),(4,b""))
        self.assertEqual(reference(INPUT.pack(2*Q+1,*([Q]*15)),40,0),(2,b""))

    @unittest.skipUnless(os.environ.get("FOUR_LIB"),"requires compiled HIA output")
    def test_compiled(self):
        p = Path(os.environ["FOUR_LIB"])
        observed = json.loads((BASE/"four_controls.json").read_bytes())
        self.assertEqual(exercise(p),observed["exercise"])
        fn = Four(p)
        for k in (-1,16,False):
            with self.assertRaises(ValueError):
                fn.score([[0]*4]*4,k)
