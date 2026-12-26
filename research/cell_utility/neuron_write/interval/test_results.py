from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).parent


class Integrity(unittest.TestCase):
    def test_records(self):
        raw = (ROOT/"sealed.json").read_bytes()
        sealed = json.loads(raw)
        data = json.loads((ROOT/"results.json").read_bytes())
        self.assertEqual(sha256(raw).hexdigest(),data["seal"])
        for k,v in sealed["code"].items():
            self.assertEqual(sha256((ROOT/k).read_bytes()).hexdigest(),v,k)
        self.assertEqual((ROOT/"seed.txt").read_text().strip(),data["seed_hex"])
        self.assertFalse(data["passed"])
        self.assertTrue(data["restored"])
        self.assertEqual(len(set(data["prefixes"])),48)
        for k,v in data["raw"].items():
            t = v["transfer"]
            self.assertEqual(t["hits"],sum(t["per_prefix"]))
            self.assertEqual(t["hits"],sum(t["per_task"]))
            for name in ("ordinary","similar"):
                self.assertEqual(v[name]["kept"]+sum(v[name]["changes_by_prompt"]),288)
            if k!="original":
                self.assertEqual(k==data["post_gate"][k],sealed["candidates"][k]["accepted"])
        first = json.loads((ROOT/"fit_time.json").read_bytes())["median"]
        self.assertEqual(data["faster_first"],first["interval"]["cpu_ms"]<first["bp"]["cpu_ms"])
        self.assertEqual(data["raw"]["interval"]["transfer"]["hits"],276)
        self.assertEqual(data["raw"]["interval"]["similar"]["kept"],140)
