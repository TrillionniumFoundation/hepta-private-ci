import unittest
from .report import read,Counter
from .search import MODES


class Test(unittest.TestCase):
    def test_counts(self):
        for domain in read()["domains"].values():
            for block in domain.values():
                for label,panel in block["panels"].items():
                    r = Counter(panel["all"])
                    self.assertEqual(r["n"],block["pre"]["tasks"]*4)
                    self.assertEqual(r["valid"]+r["excluded"],r["n"])
                    self.assertEqual(r["charged"],3*r["n"])
                    self.assertEqual(r["valid"],r["searched"]+r["db"])
                    self.assertEqual(r["clean"],panel["clean"].get("n",0))
                    self.assertEqual(r["opening"],panel["opening"].get("n",0))
                    self.assertLessEqual(r["candidates"],r["operations"])
                    self.assertEqual(r["cut"],0)
                    for mode in MODES:
                        self.assertEqual(r[mode+"/db"],sum(v for k,v in r.items() if k.startswith(mode+"/length_")))
                        self.assertLessEqual(r[mode+"/reward"],r[mode+"/db"])

    def test_language(self):
        for domain in read()["domains"].values():
            for block in domain.values():
                for panel in block["panels"].values():
                    for stats in panel.values():
                        r = Counter(stats)
                        for field in ("db","reward"):
                            for k in ("reorder","weave"):
                                self.assertLessEqual(r["prune/"+field],r[k+"/"+field])
                                self.assertLessEqual(r[k+"/"+field],r["pool/"+field])
                            for k in ("prune","reorder"):
                                self.assertEqual(r["pool/"+field]-r[k+"/"+field],r["pool_over_"+k+"/"+field])
                                self.assertLessEqual(r["weave_over_"+k+"/"+field],r["pool_over_"+k+"/"+field])
