from fractions import Fraction as F
from unittest import TestCase
import json
from prefix import root,DOMAINS
from .run import HERE,BASIS,lock,NAMES


class Recheck(TestCase):
    def test_audit(self):
        prior = json.loads((BASIS/"results.json").read_bytes())
        selected = json.loads((HERE/"decisions.json").read_bytes())
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual((data["source"],data["prior"]),(lock(),root(selected)))
        self.assertEqual((selected["source"],selected["prior"]),(lock(),root(prior)))
        for d in DOMAINS:
            z = data["time"][d]
            valid = data["excluding_inversions"][d]
            self.assertEqual(valid["tasks"],z["tasks"]-z["starts_out_of_order"])
            for mode in NAMES:
                h = z[mode]
                self.assertEqual(h["visible"]+h["pending"]+h["future"],3*z["tasks"])
                self.assertEqual(h["visible"],sum(i*h.get("known_"+str(i),0) for i in range(4)))
                self.assertLessEqual(h["guaranteed_change"],h["possible_change"])
                self.assertEqual(h["dropped_gain"],h["dropped_positive"]-h["dropped_negative"])
                self.assertLessEqual(h["dropped_changed"],h["visible"])
            self.assertEqual(data["cases"][d]["policy"]["trial"],prior["cases"][d]["policy"]["primary"])
            low,high = z["fixed"]["min_late"],z["fixed"]["max_late"]
            trial = F(data["cases"][d]["policy"]["trial"]["fourth"]["solved"])
            self.assertTrue(low<=trial<=high)

    def test_accounting(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for tab in ("cases","excluding_inversions"):
            for d,summary in data[tab].items():
                arms = summary["policy"]
                for v in NAMES:
                    activated,baseline = arms[v],arms[v+"_prior"]
                    for k in ("solved","agent_cost","user_cost","switches"):
                        def first_three(policy):
                            return F(policy["all"][k])-F(policy["fourth"][k])
                        self.assertEqual(first_three(activated),first_three(baseline))
                    for period in ("all","fourth"):
                        a = activated[period]
                        self.assertEqual(F(a["net10"]),F(a["gain"])-F(a["switches"])/10)
                if tab=="excluding_inversions":
                    self.assertEqual(arms["nominal"],arms["early"])
