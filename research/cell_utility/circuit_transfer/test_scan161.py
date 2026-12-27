from copy import deepcopy
from pathlib import Path
import json
import os
import unittest

import review161 as r
import scan_steps as s


def read(k):
    return json.loads((s.HERE/(k+".json")).read_bytes())


class Recheck(unittest.TestCase):
    def test_snapshot(self):
        previous = read("scan155")
        scans = read("scan161")
        self.assertEqual([x["end"] for x in previous],[x["start"] for x in scans])
        self.assertEqual([a["main"]==b["main"] for a,b in zip(previous,scans)],[False,True])
        self.assertEqual([sum(x[k] for x in scans) for k in ("heads","moved","added","commits","paths","docs","bytes")],
                         [6347,14,0,262,1755,161,1257178])
        large = next(x for x in read("snap161")[0]["changes"] if x["paths"]>=300)
        self.assertEqual((large["tree_count"],large["paths"],len(large["docs"])),(151,606,2))

    def test_summary(self):
        x = read("review161")
        self.assertEqual(x["cells"]["stages"]["q_full"][0],[77,144,199])
        self.assertEqual(x["sync"]["disagreement"],107669)
        self.assertEqual(x["interface"]["accepted"]["admitted"],102)
        self.assertEqual(x["sync"]["closed"],7529184)
        times = [z for g in x["checkpoints"].values() for z in g["elapsed_ns"]]
        self.assertEqual([sum(z[2]<z[k] for z in times) for k in (0,1)],[4,3])

    @unittest.skipUnless(os.getenv("AUDIT_STEPS"),"local public readbacks")
    def test_readbacks(self):
        root = Path(os.environ["AUDIT_STEPS"])
        self.assertEqual(s.run(root,*"88 94 99 105 110 115 124 130 133 139 145 155 161".split()),read("scan161"))
        m = s.material(root,"161")
        self.assertEqual(len(m),8)
        self.assertEqual(r.summary(m),read("review161"))
        for f,path,address in (
                (r.cells,"cell_routing_20261226/span_cluster.json",["changes","q_full",0,"delta"]),
                (r.cells,"cell_routing_20261226/span_sdk.json",["observations","1_q_full",0]),
                (r.cells,"recheck/wide_verified.json",["directed",1]),
                (r.sync,"student_teacher_crosssync/audit.json",["bills","pull","per_cycle",0]),
                (r.interface,"evidence/coefficient_bridge_summary.json",["native_argmax_histogram","6"]),
                (r.interface,"qwen_counter/counter.json",["analysis","on","arms","128","both","stop"]),
                (r.transfer,"v10b_transfer_guard/evidence.json",["panels","transfer","run",0]),
                (r.checkpoints,"v10b_single_checkpoints/observations.json",["samples",0,"counts","migration_reads"])):
            bad = deepcopy(m)
            node = bad[path]
            for k in address[:-1]:
                node = node[k]
            node[address[-1]] += 1
            with self.subTest(path=path), self.assertRaises(ValueError):
                f(bad)
