from pathlib import Path
import json
import os
import unittest
import calc_replicate as r


class Port(unittest.TestCase):
    def test_split(self):
        self.assertEqual(r.split("  A 3.0. How much? "),("A 3.0.","How much?"))
        self.assertEqual(r.split("12.4 plus 3?"),("12.4 plus 3?",""))
        self.assertEqual(r.split("A! B. C?"),("A! B.","C?"))

    def test_filter(self):
        rows = [dict(iIndex=i,sQuestion=text) for i,text in enumerate(("Known"," X","x","y"))]
        rows[-1]["iIndex"] = 1232857298
        keep,excluded = r.selected(rows,{"known"})
        self.assertEqual(keep,[(1," X")])
        self.assertEqual(excluded,{"example":1,"duplicate":1,"previous":1})
        self.assertEqual(r.answers(dict(lSolutions=["1.25","5/4","bad","1/0",None])),{r.F(5,4)})

    def test_oversize(self):
        self.assertEqual(r.checked_actions("1.23456789012345678 and 2"),[None]*4)
        self.assertEqual(r.checked_actions("6 then 3"),[3,9,18,2])

    def test_payments(self):
        def scenario(net):
            return {"source":dict(masks={"11":dict(net=net,hits=5)},policies={"base":1},frozen={"hits":3})}
        data = r.evaluate(scenario([0,0,0,1]),(11,),1000)
        self.assertFalse(data["passes"])
        self.assertTrue(data["new_agreement_possible"])
        self.assertEqual(sum(data["after"]),1)
        self.assertTrue(r.evaluate(scenario([-433000,200000,663000,-429999]),(11,),1000)["passes"])

    def test_online(self):
        x = r.np.zeros((17,257))
        x[:,-1] = 1
        passed = set()
        def record(b,items):
            self.assertTrue(all(i*8//17==b and len(z)==8 for i,w,z in items))
            passed.update(i for i,w,z in items)
        def label(j):
            self.assertIn(j,passed)
            return [1,0,0,0]
        z = r.simulate(list(range(17)),x,label,r.np.zeros((257,4)),record)
        self.assertEqual(z["masks"]["11"]["hits"],17)
        self.assertEqual(z["masks"]["11"]["extra"][2],0)
        self.assertEqual(sum(z["masks"]["15"]["extra"]),45)


    def test_result(self):
        out = json.loads(Path(__file__).with_name("calc_replicate.json").read_bytes())
        self.assertEqual(out["n"]+sum(out["excluded"].values()),out["rows"])
        self.assertEqual([out[k] for k in ("n","missing_answer","insufficient","out_of_range")],[1491,0,0,15])
        self.assertEqual(r.evaluate(out["panels"],r.EVENTS,out["n"]),out["primary"])
        self.assertEqual(r.evaluate(out["panels"],r.FOUR,out["n"]),out["four"])
        self.assertEqual(out["primary"]["after"][2],-1188533)
        self.assertEqual(out["primary"]["worst_vs_best_constant"],28)
        self.assertFalse(out["passed"] or out["production"] or out["settlement"])
        for name,hits in zip(r.TAGS,[402,364,455]):
            panel = out["panels"][name]
            self.assertEqual(panel["masks"]["11"]["hits"],hits)
            for k,v in panel["masks"].items():
                self.assertEqual(sum(v["owners"]),v["hits"])
                self.assertEqual(v["hits"]-302,v["new"]-v["lost"])
                self.assertEqual(sum(v["net"]),100000*(v["hits"]-302)-500*sum(v["extra"]))

    @unittest.skipUnless(os.getenv("COSEAL175"),"public decision logs")
    def test_seals(self):
        out = json.loads(Path(__file__).with_name("calc_replicate.json").read_bytes())
        for name,v in out["panels"].items():
            seen = []
            for b,h in enumerate(v["seals"]):
                path = Path(os.environ["COSEAL175"])/(name+str(b)+".json")
                self.assertEqual(r.sha256(path.read_bytes()).hexdigest(),h)
                seen.extend(j for j,z,w in json.loads(path.read_bytes()))
            self.assertEqual(sorted(seen),list(range(1491)))


if __name__=="__main__":
    unittest.main()
