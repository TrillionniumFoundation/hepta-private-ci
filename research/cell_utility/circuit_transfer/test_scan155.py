import copy
import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import scan_integration
import review155 as r


def read(name):
    return json.loads((s.HERE/name).read_bytes())


SCANS = read("scan155.json")
RESULT = read("review155.json")
PINS = read("snap155.json")
STEPS = "88 94 99 105 110 115 124 130 133 139 145 155".split()
INPUT = os.getenv("AUDIT_STEPS")


class MovedMain(unittest.TestCase):
    def test_main(self):
        old = read("scan145.json")
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([a["main"]==b["main"] for a,b in zip(old,SCANS)],[False,True])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","added","commits","paths","docs","bytes")],
                         [6347,14,3,245,47329,157,1167804])
        fake = {"sweep":{"main":"b","del":[],"moves":[["main","a","b"]],"added":[],"size":1,"distinct":1},
                "changes":[dict(branch="main",status="ahead",paths=1,commits=1,docs=[],**{"from":"a","to":"b"})],"new":[]}
        self.assertEqual(s.scan({"main":"a"},fake,s.HERE)["main"],"b")
        for key in ("a","c"):
            fake["sweep"]["main"] = key
            with self.assertRaises(ValueError):
                s.scan({"main":"a"},fake,s.HERE)

    def test_large_branch(self):
        c = PINS[0]["new"][0]
        receipt = read("inventory155.json")
        scan_integration.verify(c,receipt)
        self.assertEqual((receipt["paths"],receipt["retained_md"],receipt["distinct_md_blobs"]),(46130,3150,2989))
        receipt["md_bytes"] -= 1
        with self.assertRaises(ValueError):
            scan_integration.verify(c,receipt)

    def test_summary(self):
        self.assertEqual(RESULT["e6"]["certified"],0)
        self.assertEqual(len(RESULT["e6"]["empirical"]),2)
        self.assertEqual(RESULT["matched"]["ridge"][:3],[193,1372,422])
        self.assertEqual(RESULT["collective"]["q_full"][0],[27,37,61])
        self.assertEqual(RESULT["chain"]["router"],[4,7,-11])
        self.assertEqual(sum(row[0] for row in RESULT["editing"]["generation"].values()),85)

    @unittest.skipUnless(INPUT,"source archives")
    def test_source(self):
        base = Path(INPUT)
        self.assertEqual(s.run(base,*STEPS),SCANS)
        m = s.material(base,"155")
        self.assertEqual(len(m),15)
        self.assertEqual(r.recalc(m),RESULT)
        for fn,path,keys,value in (
            (r.e6,"holdout/EMPIRICAL_POOLED_ENCLOSURES.json",["rows",0,"J",0],"0"),
            (r.e6,"clock_scope/TWO_STUDY_ERROR_BUDGET.json",["studies",1,"frozen_log_factor"],13),
            (r.e6,"holdout/PAIRED_STATISTICS.json",["summaries",17,"independent_observations"],256),
            (r.matched,"action_transfer/matched_eval.json",["rows","plain83","selected","free","hits"],900),
            (r.editing,"qwen_full/report-extra.json",["generation","lower_off","results","128","all","correct"],22),
            (r.collective,"cell_routing_20261226/collect_report.json",["results","2","q_full","ranks",0,1],7),
            (r.chain,"v10b_causal_file_routing/readback.json",["folds",2,"files",4,5],999),
            (r.chain,"trajectory-useful-learning/cohort_release.json",["single",2,"authorized"],True),
        ):
            altered = copy.deepcopy(m)
            item = altered[path]
            for k in keys[:-1]:
                item = item[k]
            item[keys[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                fn(altered)


if __name__=="__main__":
    unittest.main()
