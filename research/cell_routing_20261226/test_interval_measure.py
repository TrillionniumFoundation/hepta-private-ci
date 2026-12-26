"""Verify paired observations and exact output identities without running a benchmark."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from interval_build import PROGRAMS
from interval_measure import summary,vectors
from interval_variants import ARMS,variant

HERE = Path(__file__).resolve().parent


def read(stem):
    return json.loads((HERE/(stem+".json")).read_bytes())


class Measured(unittest.TestCase):
    def test_original_unchanged_and_only_helpers_differ(self):
        for name,old in PROGRAMS.items():
            raw = [variant(name,mode) for mode in ARMS[:4]]
            self.assertEqual(sha256(raw[0]).hexdigest(),old)
            self.assertEqual(len({s.partition(b"fn read_word(")[0] for s in raw}),1)
            self.assertEqual(len(set(raw)),4)

    def test_measurements_and_paired_target(self):
        for host in ("A","B"):
            r = read("interval_time_"+host)
            self.assertEqual(r["corpus"],read("interval_checks"))
            result = summary(r)
            self.assertEqual(result,read("interval_medians_"+host))
            self.assertEqual(len(r["results"]),8)
            for n in (2,64,1024,4096):
                for method,data in vectors(n).items():
                    k = method+str(n)
                    self.assertEqual(sha256(data[0]).hexdigest(),r["results"][k]["input"])
                    if n==4096:
                        self.assertLess(result[k]["both"]["bound"][1],1)

    def test_hia_images_and_compiler_inputs(self):
        a,b = (read("interval_time_"+host) for host in ("A","B"))
        self.assertEqual(set(a["builds"]),set(ARMS))
        self.assertEqual(set(b["builds"]),set(ARMS))
        for mode in ARMS[:4]:
            for k in ("compiler","programs","probe","revision"):
                self.assertEqual(a["builds"][mode][k],b["builds"][mode][k])
            for name in PROGRAMS:
                h = sha256(variant(name,mode)).hexdigest()
                self.assertEqual(a["builds"][mode]["programs"][name],h)
                x,y = (r["builds"][mode]["results"][name] for r in (a,b))
                for k in ("core_sha256","compiler_wire_sha256","object_sha256","artifact_sha256"):
                    self.assertEqual(x[k],y[k])
                for data in (x,y):
                    self.assertFalse(data["fallback_used"] or data["python_emitter_used"])
        for k in a["results"]:
            self.assertEqual(a["results"][k]["output"],b["results"][k]["output"])

    def test_replay(self):
        expected = sha256((HERE/"interval_replay.json").read_bytes()).hexdigest()
        data = read("interval_replay_times")
        self.assertEqual(set(data),{"A","B"})
        for row in data.values():
            self.assertEqual(set(row),{"original","both"})
            for elapsed,h in row.values():
                self.assertGreater(elapsed,0)
                self.assertEqual(h,expected)


if __name__=="__main__":
    unittest.main()
