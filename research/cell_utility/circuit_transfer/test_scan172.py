from copy import deepcopy
from pathlib import Path
import json
import os
import unittest
import review172 as r
import scan_steps as s


def read(k):
    return json.loads((s.HERE/(k+".json")).read_bytes())


class Recheck(unittest.TestCase):
    def test_snapshot(self):
        scans = read("scan172")
        self.assertEqual([x["end"] for x in read("scan161")],[x["start"] for x in scans])
        self.assertEqual([x["main"] for x in read("scan161")],[x["main"] for x in scans])
        self.assertEqual([sum(x[k] for x in scans) for k in ("heads","moved","added","commits","paths","docs","bytes")],
                         [6347,16,0,246,1685,178,1264939])
        large = [(x["paths"],x["tree_count"]) for pin in read("snap172") for x in pin["changes"] if x["paths"]>=300]
        self.assertEqual(sorted(large),[(342,50),(369,62)])

    def test_totals(self):
        m = read("review172")
        self.assertEqual(m["distribution"]["budget"][0],[0,57,230,55])
        self.assertEqual([m["reads"][k] for k in ("any","same","actions")],[764,936,1056])
        self.assertEqual(m["changes"]["novel"],[[288,1232,27568],[288,2032,26768]])
        self.assertEqual(m["growth"]["saved"],195977)

    @unittest.skipUnless(os.getenv("AUDIT_STEPS"),"raw public readbacks")
    def test_external(self):
        base = Path(os.environ["AUDIT_STEPS"])
        self.assertEqual(s.run(base,*"88 94 99 105 110 115 124 130 133 139 145 155 161 172".split()),read("scan172"))
        m = s.material(base,"172")
        self.assertEqual(len(m),8)
        self.assertEqual(r.review(m),read("review172"))
        for fn,path,keys in (
            (r.distribution,"cell_routing_20261226/desk_shift_primary.json",["rows",0,5]),
            (r.distribution,"cell_routing_20261226/desk_shift_summary.json",["primary","budget",0,1]),
            (r.distribution,"cell_routing_20261226/desk_fosd_time.json",["reps"]),
            (r.changes,"recheck/desk_cross_score.json",["panels","novel","results","set-77","hits"]),
            (r.growth,"seven_cell_robust_credit/grow_report.json",["blocks",0,"sums","X",0]),
            (r.edits,"contrast_gpu/result.json",["results","stable","rows","bp64","ce",0]),
            (r.reads,"cell-routing-20261226/desk_reads.json",["total",300]),
            (r.reads,"cell-routing-20261226/desk_bound.json",["curves","wins",2,"net"]),
        ):
            d = deepcopy(m)
            v = d[path]
            for key in keys[:-1]:
                v = v[key]
            v[keys[-1]] += 1
            with self.subTest(path=path), self.assertRaises(ValueError):
                fn(d)
