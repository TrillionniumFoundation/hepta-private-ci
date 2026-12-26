from statistics import median
from unittest import TestCase
from budget159.reproduce import read
from .generate import HERE


class CommonMatrix(TestCase):
    def test_numeric(self):
        old = read(HERE.parent/"learn","native.json")
        run = read(HERE,"verified.json")
        new = read(HERE,"native.json")
        self.assertEqual(run["identity"],read(HERE,"lock.json"))
        self.assertEqual(run["core"]["steps"],24021149)
        self.assertEqual(len(new),15)
        for k,v in old.items():
            self.assertEqual(new[k]["values"],[0])
            a,b,c = new[k]["buffers"]
            self.assertEqual([x["byte_length"] for x in (a,b,c)],[23752,13144,1272])
            self.assertEqual(b["sha256"],v["scratch_sha256"])
            self.assertEqual(c["sha256"],v["output_sha256"])
        self.assertEqual(new["long"],dict(wrapper="E_HIA_BUFFER_EXTENT",executed=False))
        self.assertEqual(sorted(x["values"][0] for k,x in new.items() if k not in old and k!="long"),
                         [1,1,1,3,3,3,5,6,7,7])

    def test_measurement(self):
        summary = read(HERE,"comparison.json")
        timings = read(HERE,"timing.json")
        for label,n in (("single",12),("eight",5)):
            z = timings[label]
            self.assertEqual(len(z),n)
            for field in ("native_ns","wall_ns"):
                ratios = [row["old"][field]/row["common"][field] for row in z]
                self.assertEqual(summary[label][field],dict(median_ratio=median(ratios),
                                  faster=sum(v>1 for v in ratios)))
        self.assertTrue(summary["passed"])
        self.assertEqual(summary["single"]["native_ns"]["faster"],12)
        self.assertEqual(summary["single"]["wall_ns"]["faster"],8)
