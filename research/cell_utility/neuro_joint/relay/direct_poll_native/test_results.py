import unittest
from statistics import median
from .report import read,summary,root,json,HERE


class Check(unittest.TestCase):
    def test_parent(self):
        records,trials = read()
        old = json.loads((HERE/"../direct_poll_edge/results.json").read_bytes())
        self.assertEqual(records["prior"],root(old))
        all_rows = records["records"]["all"]
        rows = []
        for key,g in records["records"].items():
            self.assertEqual(g["rows"],sum(g["actions"]))
            self.assertLessEqual(g["distinct"],g["rows"])
            if key!="all":
                rows.append(g)
                i,mode = key.split("/")
                n = old["split"][int(i)]["intervals"] if mode=="continuous" else 1
                self.assertEqual(g["cases"],n)
        self.assertEqual(all_rows["actions"],[sum(x) for x in zip(*(row["actions"] for row in rows),strict=True)])

    def test_trials(self):
        records,trials = read()
        rows = records["records"]["all"]["rows"]
        groups = summary(trials)
        self.assertEqual(set(groups),{"ffi/1","ffi/4096","driver/1","driver/4096"})
        for name in groups:
            caller,chunk = name.split("/")
            n = int(chunk)
            repeat = 1 if caller=="ffi" and n==1 else 32
            for t in trials:
                v = t["measure"]["trials"][name]
                self.assertEqual(v["rows"],rows*repeat)
                self.assertEqual(v["calls"],repeat*((rows+n-1)//n))
                for j,order in enumerate(v["order"]):
                    self.assertEqual(order,["empty","c","hia"][::(-1 if (j+t["reverse"])%2 else 1)])
                for entry in ("empty","c","hia"):
                    series = v["ns"][entry]
                    self.assertEqual(len(series),7)
                    self.assertTrue(all(min(pair)>0 for pair in series))
                    self.assertEqual(v["median_per_row"][entry],
                                     [median(y)/v["rows"] for y in zip(*series,strict=True)])
