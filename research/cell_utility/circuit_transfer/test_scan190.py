from copy import deepcopy
from pathlib import Path
import os
import unittest
import json
import review190 as r
import scan_steps as s


def read(key):
    return json.loads((s.HERE/(key+".json")).read_bytes())


class Latest(unittest.TestCase):
    def test_scan(self):
        a,b = read("scan182"),read("scan190")
        self.assertEqual([z["end"] for z in a],[z["start"] for z in b])
        self.assertEqual(b[0]["main"],"731ae66ebe30e5b4591a149c1204d91d143eb571")
        self.assertEqual(a[1]["main"],b[1]["main"])
        self.assertEqual([sum(t[k] for t in b) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6347,13,159,1061,129,701716])

    def test_receipts(self):
        a = read("review190")
        self.assertEqual(a["actor"],63400)
        self.assertEqual([a[k] for k in ("empirical","qualified")],[26,0])
        self.assertEqual(a["hia_calls"],2240)
        self.assertEqual(a["timing"],{"serial":7,"resident":28,"grouped":30})
        self.assertEqual(a["links"],[41728,18840,18240])
        self.assertEqual(a["above"],7)

    @unittest.skipUnless(os.getenv("SNAP_PAIR"),"two successive GitHub lists and changed documents")
    def test_branch_pair(self):
        root = Path(os.environ["SNAP_PAIR"])
        for i,pin in enumerate(read("snap190")):
            def listing(n):
                return json.loads((root/("heads%d-%d.json"%(n,i))).read_bytes())
            heads = listing(182)
            self.assertEqual(s.fold(heads),read("scan182")[i]["end"])
            self.assertEqual(s.scan(heads,pin,root/"recheck190"),read("scan190")[i])
            self.assertEqual(heads,listing(190))

    @unittest.skipUnless(os.getenv("AUDIT_STEPS"),"upstream materials")
    def test_rebuild(self):
        root = Path(os.environ["AUDIT_STEPS"])
        d = s.material(root,"190")
        self.assertEqual(r.review(d),read("review190"))
        for name,keys in [
            ("audit/INDEPENDENT_FOSD_AUDIT.public.json",["differences",0,"candidate_minus_parent","mean",0]),
            ("cell_routing_20261226/massive_counts.json",[0,5]),
            ("seven_cell_robust_credit/settle_time_first.json",[0,"actor","elapsed_ns",0]),
            ("cell_routing_20261226/massive_m_traffic.json",["native_calls"]),
        ]:
            clone = deepcopy(d)
            a = clone[name]
            for q in keys[:-1]:
                a = a[q]
            a[keys[-1]] += 5
            with self.subTest(name=name),self.assertRaises(ValueError):
                r.review(clone)
