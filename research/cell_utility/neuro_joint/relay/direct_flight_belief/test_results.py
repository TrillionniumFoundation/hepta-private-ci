from fractions import Fraction as F
from unittest import TestCase
import json
from .run import HERE,DATA,lock,digest,SPLITS,ROLES,KEYS,CONDITIONS
from .tree import FIELDS,RULES,INDEPENDENT,marginal


class Recorded(TestCase):
    def test_source(self):
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["fields"],list(FIELDS))
        self.assertEqual(result["input"],digest(json.loads((DATA/"results.json").read_bytes())))

    def test_histories(self):
        result = json.loads((HERE/"results.json").read_bytes())
        for role in ROLES:
            for key in KEYS:
                pair = result[role][key]
                for law,truth in CONDITIONS:
                    condition = law+"/"+truth
                    for part in SPLITS:
                        choices = [pair[v][condition][part] for v in ("clock","sizes")]
                        self.assertEqual(choices[0]["controls"],choices[1]["controls"])
                        if law==truth and part=="fit":
                            self.assertGreaterEqual(F(choices[0]["best"][0]),F(choices[1]["best"][0]))
                        for rows in choices:
                            ceiling = F(rows["controls"][0])
                            for rule in RULES:
                                a = dict(zip(FIELDS,map(F,rows[rule]),strict=True))
                                self.assertLessEqual(a["gain"],ceiling)
                                self.assertEqual(a["asks"],a["successes"]+a["failures"])
                                self.assertEqual(a["writes_fee"],8*a["asks"])
                                self.assertEqual(a["ack"],a["asks"])
                                self.assertEqual(a["extra"],2*(rule=="gross")*a["asks"])
                                self.assertEqual(a["gain"],a["saved"]-a["replies"]-a["ack"]-a["extra"]-a["writes_fee"])
                                p = marginal(truth)
                                self.assertEqual(a["constant"],p*(1-p)*a["slots"])
                                if part=="fit" and law==truth:
                                    self.assertEqual(a["missing_prefix"]+a["missing_feedback"],0)
                                    self.assertLessEqual(a["brier"],a["constant"])
                                    # The count can use statuses intentionally ignored
                                    # by the blind rule. Compare only equal observations.
                                    if rule!="blind":
                                        self.assertLessEqual(a["brier"],a["counter"])
                                    else:
                                        self.assertEqual(a["brier"],a["constant"])
                                    if law in INDEPENDENT and rule!="gross":
                                        self.assertEqual(a["brier"],a["constant"])
                                        self.assertEqual(a["gain"],F(rows["best"][0]))
