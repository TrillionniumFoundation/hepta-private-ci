import json
from pathlib import Path
import statistics
import unittest


HERE = Path(__file__).parent


class BatchResults(unittest.TestCase):
    def test_bytes(self):
        r = json.loads((HERE/"results.json").read_bytes())
        c = r["counts"]
        self.assertEqual((c["states"],c["calls"],c["pmfs"]),(62950,1048,128))
        self.assertEqual(c["input_output_bytes"],c["calls"]*1272+472*c["states"])
        self.assertEqual(c["separate_bytes"],2640*c["states"])
        self.assertLess(c["input_output_bytes"]*5,c["separate_bytes"])
        self.assertEqual(r["bytes_per_full_state"],472+1272/64)
        self.assertEqual(r["status"],{"0":4,"1":19,"2":3,"3":7})
        self.assertEqual(sum(r["status"].values()),r["small_cases"]+r["extra_native"])
        self.assertEqual(r["adoptions"],0)

    def test_same_input_timers(self):
        a = json.loads((HERE/"timing.json").read_bytes())
        prev = json.loads((HERE.parent/"head_timing.json").read_bytes())["runner"]
        self.assertEqual(a["faster_than_separate_panel"],
                         a["full"]["process_wall_ns"]<prev["process_wall_ns"])
        self.assertEqual(len(a["paired"]),12)
        for timer in ("native_ffi_ns","process_wall_ns"):
            ratios = [p["separate"][timer]/p["packed"][timer] for p in a["paired"]]
            if timer=="process_wall_ns":
                self.assertEqual(a["wins"],sum(x>1 for x in ratios))
                self.assertEqual(a["wins"],12)
                self.assertAlmostEqual(statistics.median(ratios),2.39008,places=5)
            else:
                self.assertLess(statistics.median(ratios),1.)
