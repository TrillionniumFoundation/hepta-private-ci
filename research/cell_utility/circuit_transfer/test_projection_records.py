import hashlib
import json
from pathlib import Path
import unittest
import projection_select as s
from projection_ray_fit import prefer, FAMILIES


def read(name):
    return json.loads(Path(__file__).with_name("projection_"+name+".json").read_bytes())


class Records(unittest.TestCase):
    def test_staged_manifest(self):
        for point in read("local_history")["local_checkpoints"]:
            for filename, digest in point["sha256"].items():
                self.assertEqual(hashlib.sha256(Path(__file__).with_name(filename).read_bytes()).hexdigest(),
                                 digest)

    def test_grids(self):
        lock, rays = read("lock"), read("ray_lock")
        for key, case in rays.items():
            self.assertEqual(case["data"], lock[key]["data"])
            for fam in FAMILIES:
                rec = case[fam]
                first = min(rec["points"], key=lambda v: prefer(v, fam))
                self.assertEqual((first["i"], first["grid"]), (rec["winner"], rec["grid"]))
            for tag in ("bp", "direct"):
                m = lock[key][tag]
                self.assertEqual(min(m["grid"], key=s.pref)["i"], m["selected"])

    def test_held_totals(self):
        base, rays, fleet = read("score"), read("ray_score"), read("transfer")
        physical = read("native")
        self.assertEqual(set(physical), {d+"_"+t for d in ("airline", "retail") for t in s.tr.NAMES})
        for key, row in physical.items():
            for tag, value in row.items():
                if tag.startswith("ray_"):
                    score = rays[key][tag[4:]]
                elif tag in ("full", "removed"):
                    score = fleet[key][tag]
                else:
                    score = base[key][tag]
                self.assertEqual((value["mask_changed"], value["raw_changed"]), (0, 0))
                self.assertEqual((value["rows"], value["mask_correct"], value["raw_correct"]),
                                 (score["total"], score["correct"], score["raw_correct"]))
                self.assertLess(value["maximum"], .001)
                self.assertLessEqual(score["novel_correct"], score["novel"])
                self.assertLessEqual(score["raw_correct"], score["raw_valid"])

    def test_clocks(self):
        for report in (read("clock"), read("clock2")):
            for times in report.values():
                for part, mid in times["median_ns"].items():
                    a = sorted(times["ns"][part])
                    self.assertEqual(len(a), 3 if part == "shared" else 11)
                    self.assertEqual(mid, a[len(a)//2])
                self.assertEqual(times["qualified"], times["inclusive"] >= 1.2)
