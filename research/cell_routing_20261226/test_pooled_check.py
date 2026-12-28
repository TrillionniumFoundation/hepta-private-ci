from copy import deepcopy
from unittest import TestCase

import pooled_check as pc


class Audit(TestCase):
    def setUp(self):
        self.d=pc.read()
        self.case=self.d["pooled_scores"]["cases"]["c5"]
        self.s=self.case["scores"]["clean"]
        self.t=self.d["pooled_bench"]["cases"]["c5"]

    def reject(self,label):
        with self.assertRaisesRegex(ValueError,label):
            pc.verify(self.d)

    def test_result(self):
        self.assertEqual(pc.verify(self.d),["c5"])

    def test_zero_gain_counted_as_win(self):
        self.s["effects"]["bp"]["wins"]+=1
        self.reject("signs")

    def test_wrong_support(self):
        self.case["partitions"]["drops"][2]["removed"]-=1
        self.reject("removal")

    def test_recalibration_contamination(self):
        d=self.case["partitions"]["drops"][0]
        d["rebuilt"]=d["fixed"]
        self.reject("removal")

    def test_relabel_net(self):
        self.s["effects"]["bp"]["net"]+=1
        self.reject("rescues")

    def test_p_value(self):
        self.s["effects"]["bp"]["tail"]="0"
        self.reject("tail")

    def test_action_mismatch(self):
        self.t["first"]["pooled"]=self.t["first"]["bp"]
        self.reject("timed predictions")

    def test_new_model(self):
        self.d["pooled_scores"]["parameters"]["pooled"][1]=0
        self.reject("frozen")

    def test_omitted_case(self):
        del self.d["pooled_bench"]["cases"]["d2"]
        self.reject("frozen")

    def test_wrong_median(self):
        self.t["median_ns"]["pooled"][1]-=1
        self.reject("median")

    def test_missing_sample(self):
        self.t["samples_ns"]["pooled"].pop()
        self.reject("sample")

    def test_both_times_required(self):
        values=self.t["samples_ns"]["pooled"]
        for pair in values:
            pair[1]+=10**9
        self.t["median_ns"]["pooled"][1]+=10**9
        self.reject("speed")
        self.t["faster"]=False
        self.assertEqual(pc.verify(self.d),[])

    def test_one_sided_seven_intents(self):
        def panel(w):
            effects={arm:dict(cluster_gain=[1]*w+[0]*(7-w),wins=w,losses=0,ties=7-w,
                net=w,saved=w,lost=0,tail=str(pc.Fraction(1,1<<w))) for arm in pc.ARMS-{"pooled"}}
            return dict(count=7,hits={arm:(w if arm=="pooled" else 0) for arm in pc.ARMS},
                        effects=effects,passed=w==7)
        self.assertFalse(pc.verify_scores(panel(6),7,7))
        self.assertTrue(pc.verify_scores(panel(7),7,7))
        false_claim=deepcopy(panel(6))
        false_claim["passed"]=True
        with self.assertRaisesRegex(ValueError,"quality"):
            pc.verify_scores(false_claim,7,7)
