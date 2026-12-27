from copy import deepcopy
from pathlib import Path
import os
import json
import unittest
import review182 as r
import scan_steps as s


def read(k):
    return json.loads((s.HERE/(k+".json")).read_bytes())


class Recent(unittest.TestCase):
    def test_manifest(self):
        a,b = read("scan172"),read("scan182")
        self.assertEqual([t["end"] for t in a],[t["start"] for t in b])
        self.assertEqual([t["main"] for t in a],[t["main"] for t in b])
        self.assertEqual([sum(t[k] for t in b) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6347,12,175,1057,134,876884])
        self.assertEqual([(q["tree_count"],q["paths"]) for d in read("snap182") for q in d["changes"] if q["paths"]>=300],[(92,450)])

    def test_summary(self):
        v = read("review182")
        self.assertEqual(v["routing"]["counts"],[300,450])
        self.assertEqual(v["edits"]["arithmetic"],[[240,33],[132,0]])
        self.assertEqual(v["stations"]["pairs"]["q_A16-q_X"],[49,1,928,154847])
        self.assertEqual(v["teacher"]["sizes"],[712,472,2320])

    @unittest.skipUnless(os.getenv("AUDIT_STEPS"),"upstream snapshot files")
    def test_inputs(self):
        root = Path(os.environ["AUDIT_STEPS"])
        self.assertEqual(s.run(root,*"88 94 99 105 110 115 124 130 133 139 145 155 161 172 182".split()),read("scan182"))
        d = s.material(root,"182")
        self.assertEqual(len(d),13)
        self.assertEqual(r.review(d),read("review182"))
        for file,path in [
            ("seven_cell_robust_credit/metro_scored.json",["records","100009426_2016","scores","q_A16",1]),
            ("fwsp_study/fisher_results.json",["rows","bias/pfg/fault","J",0]),
            ("recheck/desk_discover.json",["7.distinct.2602.0.ring.clique","wins"]),
            ("cell_routing_20261226/massive_m.json",["calibration",0])
        ]:
            copy = deepcopy(d)
            obj = copy[file]
            for part in path[:-1]:
                obj = obj[part]
            obj[path[-1]] += 1
            with self.assertRaises(ValueError):
                r.review(copy)
