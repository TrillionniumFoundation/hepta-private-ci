from statistics import median
import unittest
from .report import read,root,json,HERE,ARMS


class Check(unittest.TestCase):
    def test_parent(self):
        records,trials = read()
        old = json.loads((HERE/"../direct_poll_native/results.json").read_bytes())
        self.assertEqual(records["prior"],root(old))
        self.assertEqual(records["built"]["base"],old["built"])
        rows = records["records"]
        self.assertEqual({k:v for k,v in rows["archive"].items() if k!="fast"},old["records"]["all"])
        for key,n,fast in (("dense",46656,0),("sparse",57155,57155)):
            a,b = rows[key],rows["shuffled_"+key]
            self.assertNotEqual(a["inputs"],b["inputs"])
            self.assertEqual(a["actions"],b["actions"])
            for item in (a,b):
                self.assertEqual((item["rows"],item["distinct"],item["fast"]),(n,n,fast))

    def test_time(self):
        records,trials = read()
        for name,item in records["records"].items():
            for k in (1,4096):
                base,other = [c["measure"][name]["trials"][str(k)] for c in trials]
                for a,b in zip(base["order"],other["order"],strict=True):
                    self.assertEqual(a,b[::-1])
                    self.assertEqual(set(a),set(ARMS))
                n,r = item["rows"],records["repeat"]
                for v in (base,other):
                    self.assertEqual(v["rows"],n*r)
                    self.assertEqual(v["calls"],r*((n+k-1)//k))
                    for label in ARMS:
                        self.assertEqual(len(v["ns"][label]),7)
                        self.assertEqual(v["median_per_row"][label],
                            [median(y)/(n*r) for y in zip(*v["ns"][label],strict=True)])
