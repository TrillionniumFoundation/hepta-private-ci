from hashlib import sha256
from unittest import TestCase

from .report import HERE,read


class Bounds(TestCase):
    def setUp(self):
        self.data = read("results.json")

    def test_all_contexts(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for k,v in self.data["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        records = []
        for family in self.data["results"].values():
            for tables in family.values():
                records.extend(tables.values())
        for family in self.data["panels"].values():
            records.extend(family.values())
        self.assertEqual(len(records),36)
        for r in records:
            meta = r["summary"]
            self.assertEqual(meta["eligible"]+meta["barred"],meta["classes"])
            self.assertLessEqual(meta["eligible_rows"],meta["available"])
            scores = r["results"]
            for tail in ("high","low"):
                s,u = scores["strict_"+tail],scores["partial_"+tail]
                self.assertTrue(s["admissible"])
                self.assertLessEqual(s["switches"],meta["eligible_rows"])
                self.assertLessEqual(s["units"],u["units"])
                self.assertLessEqual(scores["trained"][tail],u["units"])
                if scores["trained"]["admissible"]:
                    self.assertLessEqual(scores["trained"][tail],s["units"])
                self.assertGreaterEqual(s["units"],0)
                self.assertEqual(s["units"],s[tail])
                self.assertEqual(u["units"],u[tail])

    def test_exact(self):
        classes = self.data["results"]["text"]["trial"]
        shared = classes["global"]
        teacher = classes["teacher"]
        self.assertEqual(shared["summary"]["eligible_rows"],15)
        self.assertEqual(shared["results"]["strict_high"]["units"],0)
        self.assertEqual(teacher["results"]["strict_low"]["units"],34)
        self.assertEqual(teacher["results"]["strict_low"]["switches"],6)
        self.assertEqual(teacher["summary"]["eligible_rows"],34)
        self.assertEqual(teacher["results"]["trained"]["maximum"],19)
        for panel in self.data["panels"]["text"].values():
            self.assertFalse(panel["results"]["trained"]["admissible"])
