"""Boundary tests only. These constructed values are never reported as observations."""
from copy import deepcopy
import json
import unittest

from decision_port import HERE,Q,calibration,channels,compare,forward,validate_record


class DecisionPort(unittest.TestCase):
    def test_integer_gate_and_positive_tie(self):
        unit=Q//2048
        for values,want in [([99],-1),([100],0),([100,100],-1),([101,100],0),([0,101],1)]:
            with self.subTest(values=values):
                drive,pred=channels(dict(kind="hia",drive_q24=[x*unit for x in values],
                                         prediction_q24=[0]*len(values),index=want))
                self.assertEqual(len(drive),5)
                self.assertEqual(pred,[0]*5)
                slot=4 if max(drive)<100*unit else drive.index(max(drive))
                self.assertEqual(slot,4 if want==-1 else want)
        self.assertEqual(channels({"kind":"pre_vm_abstain"}),([0]*5,[0]*5))

    def test_wrong_gate_or_too_many_slots(self):
        for values,want in [([Q],-1),([Q,Q],0),([Q]*5,-1),([8*Q]*2,-1)]:
            with self.assertRaises(ValueError):
                channels(dict(kind="hia",drive_q24=values,prediction_q24=[0]*len(values),index=want))

    def test_label_not_an_observation(self):
        for key in ("id","role","want","expected"):
            with self.assertRaises(ValueError):
                forward({"q":"","nodes":[],"p":[],key:None},None)

    def test_denominator_is_fixed(self):
        row=dict(actual=None,expected=None,confidence=1_000_000,ood=0,artifact="test")
        with self.assertRaises(ValueError):
            calibration([row]*99)
        with self.assertRaises(ValueError):
            calibration([row]*100)

    def test_calibration_includes_rejections(self):
        row=dict(actual=None,expected=None,confidence=1_000_000,ood=0,artifact="test")
        score=calibration([row]*50+[dict(row,expected=[1])]*50)
        self.assertEqual((score["ece"],score["far"]),(500_000,0))

    def test_mismatched_native_record(self):
        ref=dict(slot=0,confidence=1_000_000,ood=0)
        rec=dict(ref,request="case",ppm=[1_000_000,0,0,0,0],rss=1,transient=1,state=1,latency=1)
        validate_record(rec,"case",ref)
        for diff in (dict(slot=4),dict(request="wrong"),dict(ppm=[0]*5),dict(rss=0),dict(ood=1)):
            with self.assertRaises(ValueError):
                validate_record(dict(rec,**diff),"case",ref)

    def test_no_changes_to_deterministic_summary(self):
        doc=json.loads((HERE/"decision_port_results.json").read_bytes())
        compare(doc,doc)
        for key,value in (("formal_admission",True),("observations",99),("missing",[])):
            other=deepcopy(doc)
            other["results"][key]=value
            with self.assertRaises(ValueError):
                compare(doc,other)
        for key,value in (("role_evidence_sha256","0"*64),("extra",True),("queue",{})):
            other=deepcopy(doc)
            other["run_specific"][key]=value
            with self.assertRaises(ValueError):
                compare(doc,other)


if __name__=="__main__":
    unittest.main()
