import unittest
from .report import read,total
from .simulator import WRITES


class Test(unittest.TestCase):
    def test_accounting(self):
        for d,domain in read()["domains"].items():
            self.assertEqual(set(domain["full_copy_methods"]),WRITES[d])
            self.assertFalse(domain["unseen"])
            for split in ("train","held"):
                p = domain[split]
                g = p["gold"]
                t = total(p)
                self.assertEqual(g["scanned"],g["valid"]+g.get("failed",0)+g["unsupported"])
                self.assertEqual(t["scanned"],12*g["scanned"])
                self.assertEqual(t["evaluated"]+t["unsupported"]+t["invalid_gold"],t["scanned"])
                self.assertEqual(t["rollback_diff"],t["rollback_flip"]+t["rollback_diff_same_check"])
                for suffix in ("retain","rollback"):
                    for kind in ("state","score"):
                        prefix = suffix+"/"+kind+"/"
                        self.assertEqual(t["evaluated"],sum(t[prefix+w] for w in ("00","01","10","11")))

    def test_pilot(self):
        import json
        from .run import HERE
        prior = json.loads((HERE/"pilot.json").read_bytes())["domains"]
        for d,v in read()["domains"].items():
            for k in ("train","held"):
                self.assertEqual(prior[d][k]["keys"],v[k]["keys"])
                self.assertFalse(v[k]["gold"].get("error/AttributeError",0))
                self.assertFalse(total(v[k])["error/AttributeError"])
                g = v[k]["groups"]
                self.assertEqual(g["all"],g.get("excluded",0)+g["retain/n"])
                self.assertLessEqual(g["clean/n"],g["retain/n"])
                self.assertEqual(g["clean/original_extra"],g["clean/same_extra"])
