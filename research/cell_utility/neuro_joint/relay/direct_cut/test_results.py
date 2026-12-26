from hashlib import sha256
from unittest import TestCase

from .report import HERE,read


class CutResults(TestCase):
    def test_locks(self):
        data = read("results.json")
        self.assertEqual(data["source"],read("source.json"))
        for name,digest in data["source"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(sum(v["same_text"] for v in data["panels"].values()),160)
        self.assertEqual(sum(v["trials"] for v in data["panels"].values()),660)

    def test_certificates(self):
        data = read("results.json")
        all_results = list(data["panels"].values())
        for item in data["results"].values():
            classes = item["classes"]
            all_results.extend(classes.values())
            self.assertLessEqual(item["earlier"],classes["panel"]["robust"])
            self.assertLessEqual(classes["panel"]["robust"],classes["privileged"]["robust"])
            for level in ("teacher","domain"):
                self.assertLessEqual(classes["global"]["robust"],classes[level]["robust"])
                self.assertLessEqual(classes[level]["robust"],classes["panel"]["robust"])
        self.assertEqual(len(all_results),20)
        for v in all_results:
            c = v["certificate"]
            self.assertEqual(c["cut"],c["flow"])
            self.assertEqual(c["supply"]-c["flow"],c["units"])
            self.assertEqual(v["robust"],c["units"]/c["denominator"])
            self.assertGreaterEqual(v["robust"],0)
            self.assertLessEqual(v["robust"],v["other"]["uniform"])
            self.assertLessEqual(v["robust"],v["other"]["same"])
            self.assertLessEqual(v["other"]["unmatched_zero"],v["other"]["same"])
            self.assertLessEqual(v["other"]["same"],v["other"]["unmatched_one"])

    def test_totals(self):
        result = read("results.json")
        panels = result["panels"]
        trial = result["results"]["trial"]["classes"]
        self.assertEqual(panels["airline_gpt"]["robust"],0)
        self.assertEqual(trial["global"]["certificate"]["units"],18)
        self.assertEqual(trial["panel"]["certificate"]["units"],
                         sum(p["certificate"]["units"] for p in panels.values()))
        self.assertEqual(trial["domain"]["other"]["unmatched_zero"],0)
