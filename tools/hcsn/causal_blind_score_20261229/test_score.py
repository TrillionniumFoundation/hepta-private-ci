"""Constructed streams only. No public history is loaded."""
import copy
from fractions import Fraction as F
import json
import unittest
import score
import paired


def event(index,value=0,created=None,updated=None):
    c=created or f"2026-11-30T{index//60:02d}:{index%60:02d}:00Z"
    return dict(id=index,head_sha=f"{1000+index:040x}",created_at=c,updated_at=updated or c,
                conclusion="success" if value else "failure")


def sample():
    registry=[dict(order=i,repo=f"sample{i}/fixture",stratum=str((i-1)//8)) for i in range(1,49)]
    rows=[dict(order=r["order"],repo=r["repo"],status="ineligible",workflow=None,history=[],targets=[])
          for r in registry]
    hist=[event(i,i%2) for i in range(1,9)]
    test=[event(9,1,"2026-12-02T00:00:01Z","2026-12-02T00:00:07Z"),
          event(10,0,"2026-12-02T00:00:02Z","2026-12-02T00:00:04Z"),
          event(11,0,"2026-12-02T00:00:07Z","2026-12-02T00:00:08Z"),
          event(12,1,"2026-12-02T00:00:08Z")]
    rows[0].update(status="ok",workflow=1,history=hist,targets=test)
    rows[1]["status"]="unknown"
    return rows,registry


class Alignment(unittest.TestCase):
    def setUp(self):
        self.rows,self.reg=sample()

    def test_overlap(self):
        data,meta=score.screen(self.rows,self.reg)
        self.assertEqual(data,{1:[(170,1),(170,0),(84,0),(169,1)]})
        self.assertEqual(meta["stage"]["ok"],1)
        self.assertEqual(meta["stage"]["unknown"],1)
        self.assertEqual(meta["stage"]["ineligible"],46)
        self.assertEqual(meta["repositories"][0]["words"],"aaaa54a9")

    def test_update_tie(self):
        # 1 and 2 become visible at exactly the same second after all other history.
        h=self.rows[0]["history"]
        h[0]["updated_at"]=h[1]["updated_at"]="2026-11-30T17:00:00Z"
        h[0]["conclusion"]=h[1]["conclusion"]="success"
        h[1]["conclusion"]="failure"
        h[7]["conclusion"]="success"
        self.assertEqual(score.screen(self.rows,self.reg)[0][1][0],(174,1))

    def test_future_does_not_leak(self):
        first=score.screen(self.rows,self.reg)[0][1]
        self.rows[0]["targets"][0]["conclusion"]="failure"
        second=score.screen(self.rows,self.reg)[0][1]
        self.assertEqual([x for x,y in first[:3]],[x for x,y in second[:3]])
        self.assertEqual(first[3][0],second[3][0]+1)

    def test_zero(self):
        self.rows[0]["targets"]=[]
        data,s=score.screen(self.rows,self.reg)
        self.assertEqual(data,{})
        self.assertEqual(s["stage"]["ok_without_targets"],1)
        self.assertTrue(all(x["transfer"]=="insufficient" for x in paired.report(data,{})["summaries"].values()))

    def test_wrong_inputs_rejected(self):
        for mutate in [
            lambda t:t.pop(),lambda t:t.reverse(),
            lambda t:t[0].update(repo="another/fixture"),
            lambda t:t[0].update(status="unknown"),
            lambda t:t[0].update(workflow=True),
            lambda t:t[0]["targets"].reverse(),
            lambda t:t[0]["history"].pop(),
            lambda t:t[0]["history"][0].update(updated_at=score.B),
            lambda t:t[0]["history"][0].update(created_at="2026-11-31T00:00:00Z"),
            lambda t:t[0]["history"][0].update(created_at="2026-11-30T18:00:00Z"),
            lambda t:t[0]["targets"][0].update(id=2),
            lambda t:t[0]["targets"][0].update(head_sha=t[0]["history"][0]["head_sha"]),
            lambda t:t[0]["targets"][0].update(updated_at=score.D),
            lambda t:t[0]["targets"][0].update(created_at=score.C,updated_at=score.C),
            lambda t:t[0]["targets"][0].update(conclusion="cancelled"),
            lambda t:t[0]["targets"][0].update(message="not allowed"),
            lambda t:t[0].update(targets=t[0]["targets"]*7),
            lambda t:t[1].update(history=[t[0]["history"][0]])]:
            with self.subTest(case=mutate):
                altered=copy.deepcopy(self.rows)
                mutate(altered)
                with self.assertRaises(ValueError):
                    score.screen(altered,self.reg)
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}',object_pairs_hook=score.unique_keys)


class Logic(unittest.TestCase):
    def test_threshold(self):
        self.assertFalse(paired.split(.5,1))
        self.assertTrue(paired.split(.5-2**-25,1))
        self.assertTrue(paired.split(F(5,6),5))
        self.assertTrue(paired.split(13981013/(2**24),5))
        self.assertFalse(paired.split(13981014/(2**24),5))

    def test_rates(self):
        streams={1:[(1,1),(1,1),(1,1)],2:[(1,0)]}
        cols={"parent":[1.,1.]}
        b,f,r=paired.one_cell(streams,cols,cols["parent"],5)
        self.assertEqual(b["parent"],[0,1])
        self.assertEqual(f["parent"],F(5,2))
        self.assertEqual(r["parent"]["brier_micro"],.25)
        self.assertEqual(r["parent"]["fee_micro"],1.25)
        self.assertEqual((r["parent"]["fn"],r["parent"]["tn"]),(1,3))
        self.assertEqual((r["always"]["tp"],r["always"]["fp"]),(1,3))
        z=paired.one_cell({1:streams[1]},cols,cols["parent"],1)[2]
        self.assertIsNone(z["never"]["fnr"])
        with self.assertRaises(ValueError):
            paired.one_cell(streams,{**cols,"four_half":[0.,0.],"raw_four_half":[0.,0.]},cols["parent"],1)

    def test_exact(self):
        self.assertEqual(paired.sign(0,0),1)
        self.assertEqual(paired.sign(3,1),F(5,16))
        self.assertEqual(paired.holm({"a":F(1,100),"b":F(1,50),"c":F(1,5)}),
                         {"a":F(3,100),"b":F(1,25),"c":F(1,5)})
        rec,delta,stable,p=paired.contrast([F(1),F(1,2),F(1,8)],[F(0),F(1,2),F(1,2)])
        self.assertEqual((rec["wins"],rec["ties"],rec["losses"]),(1,1,1))
        self.assertFalse(stable)
        self.assertGreater(delta,0)
        self.assertEqual(p,F(3,4))

    def test_boundaries(self):
        data={r:[(r,int(not (r<6 and j<4))) for j in range(10)] for r in range(24)}
        self.assertTrue(paired.coverage(data)["sufficient"])
        for bad in ({k:rows for k,rows in data.items() if k<23},
                    {**data,23:data[23][:-1]}, {**data,5:[(5,1)]*10}):
            self.assertFalse(paired.coverage(bad)["sufficient"])

    def test_multiplicity(self):
        # Perfect predictions on constructed targets. Candidate and parent keep the same decisions.
        data={k:[(1,1)]*5+[(0,0)]*5 for k in range(24)}
        cols={k:[.125,.875] for k in paired.REF}
        for a in paired.ARMS:
            cols[a]=cols["raw_"+a]=[0.,1.]
        grid={(s,c,e):cols for s in paired.SCALES for c,e in paired.CELLS}
        r=paired.report(data,grid)
        self.assertTrue(all(z["transfer"]=="pass" for z in r["summaries"].values()))
        cols["guard"]=[0.,1.]
        t=paired.report(data,grid)
        self.assertTrue(all(z["transfer"]=="fail" and z["historical"] and z["margin"]
                            for z in t["summaries"].values()))

    def test_real_grid_synthetic_rows(self):
        _,grid=score.verify_table()
        panel,registry=sample()
        results=score.execute(json.dumps(panel).encode(),registry,grid)
        summary=results["SUMMARY.json"]
        self.assertEqual(len(results),14)
        self.assertEqual(summary["coverage"]["targets"],4)
        self.assertTrue(all(v["transfer"]=="insufficient" for v in summary["summaries"].values()))
        for name,v in results.items():
            if name.startswith("CELL_"):
                for a in paired.ARMS:
                    self.assertEqual(v["metrics"][a]["alarm_flips"],0)


if __name__=="__main__":
    unittest.main()
