import unittest
from .report import read


class Test(unittest.TestCase):
    def test_cache(self):
        counts,_ = read()
        for d,summary in counts.items():
            m = summary["modes"]
            self.assertEqual(summary["requests"],sum(summary["endpoints"]))
            for k in ("lazy","lru32","uncached"):
                self.assertEqual(m[k]["first_bytes"],m["eager"]["first_bytes"])
                self.assertEqual(m[k]["warm_bytes"],m["eager"]["warm_bytes"])
                for a,b,c in zip(m[k]["1"],m[k]["2"],m[k]["3"],strict=True):
                    for field in ("hits","misses"):
                        self.assertEqual(c[field]-b[field],b[field]-a[field])
                    if k=="lazy":
                        self.assertEqual(a["misses"],b["misses"])
                        self.assertEqual(a["records"],a["misses"])
                    if k=="lru32":
                        self.assertLessEqual(a["peak"],32)
                    if k=="uncached":
                        self.assertEqual(a["records"]+a["hits"],0)

    def test_times(self):
        counts,clocks = read()
        for d,summary in counts.items():
            for k,row in clocks[d]["modes"].items():
                self.assertTrue(all(len(row[x]["raw_ns"])==5 for x in ("setup","first","second")))
                for n,scenario in row["scenario"].items():
                    self.assertEqual(scenario["ready_bytes"],int(n)*summary["modes"][k]["warm_bytes"]+15)
                    self.assertGreaterEqual(scenario["cold_bytes"],scenario["ready_bytes"])
                    self.assertGreaterEqual(scenario["cold_cpu_ns"],scenario["ready_cpu_ns"])
                    times = [i["cpu"]+j["cpu"]+(int(n)-1)*l["cpu"]
                            for i,j,l in zip(*(row[x]["raw_ns"] for x in ("setup","first","second")),strict=True)]
                    self.assertEqual(sorted(times)[2],scenario["ready_cpu_ns"])
