"""Offline integrity tests. Run in this directory to keep the held-out lexicon isolated."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
import unittest

from check import PANEL, PREVIOUS, PLACES, ROOT, ARMS, caption, records, run, slots


class Holdout(unittest.TestCase):
    def test_protocol(self):
        manifest = ROOT / "LOCK.sha256"
        self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(),
                         "045d4b3aa6709d8298bfee55c3b39cf5edb9ad7e14a0124bbf72fbcb6b13f4ff")
        for line in manifest.read_text().splitlines():
            pin, path = line.split(maxsplit=1)
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), pin)

    def test_dates_and_rates(self):
        years = {y for r in PREVIOUS for y in r["years"]}
        seen = {r["place"] for r in PREVIOUS}
        count = Counter()
        for r in PANEL:
            self.assertNotIn(r["place"], seen)
            self.assertTrue(years.isdisjoint(r["years"]))
            a, b = map(Fraction, r["values"])
            p = int(100 * abs(b - a) / a + Fraction(1, 2))
            phrase = ("rose" if b > a else "fell") + f" by {p}%"
            count[r["years"][0]] += 1
            for arm in ARMS:
                text = caption(r, arm)
                self.assertIn(phrase, text)
                self.assertTrue(all(slots.parse(r, text)))
                self.assertEqual(PLACES.findall(slots.normalize(text)), [slots.normalize(r["place"])])
        self.assertEqual(count, {year: 6 for year in range(1952, 1998, 5)})

    def test_date_variants(self):
        self.assertEqual(slots.normalize("nineteen fifty two to nineteen sixty two"), "1952 to 1962")
        self.assertEqual(slots.normalize("nineteen ninety-seven to two thousand and seven"), "1997 to 2007")
        self.assertEqual(PLACES.findall("equatorial guinea and guinea"), ["equatorial guinea", "guinea"])

    def test_receipts(self):
        result = run()
        self.assertEqual(json.loads((ROOT / "results.json").read_text()), result)
        for k in ARMS:
            self.assertTrue(all(sum(x) == 60 for x in result[k]["pairs"].values()))
            self.assertLessEqual(result[k]["hits"]["strict"], result[k]["hits"]["same_pcm"])
            self.assertLessEqual(result[k]["hits"]["strict"], result[k]["hits"]["compressed"])
        left = records("year_media.jsonl")
        right = records("place_media.jsonl")
        for x, y in zip(left, right, strict=True):
            self.assertEqual(x["hashes"]["still.png"], y["hashes"]["still.png"])
            self.assertNotEqual(x["hashes"]["speech.wav"], y["hashes"]["speech.wav"])
            self.assertNotEqual(x["hashes"]["motion.mp4"], y["hashes"]["motion.mp4"])


if __name__ == "__main__":
    unittest.main()
