import json
import os
import unittest
import calc_transfer as r


class TestTransfer(unittest.TestCase):
    def test_fields(self):
        raw = json.dumps([dict(Body="a",Question="b",ID="0",Equation="c",Answer=9)])
        self.assertEqual(r.input_rows(raw),[("a","b")])

    def test_group(self):
        x = r.p.features("buy 2 apples with 4")
        def row(j,op):
            return r.s.unit(j,j%4,x,((op,("x",0),("x",1)),))
        a,b,c = row(0,"+"),row(1,"-"),row(2,"-")
        self.assertEqual(r.vote([(5,6,a),(4,6,b),(4,6,c)]),1)
        self.assertEqual(r.vote([(5,6,a),(5,6,b)]),0)
        self.assertIsNone(r.vote([]))

    def test_rank(self):
        x = r.p.features("buy 2 apples with 4")
        cells = [r.s.Cell(i) for i in range(4)]
        for j in range(19,-1,-1):
            cells[j%4].add(r.s.unit(j,j%4,x,(("+",("x",0),("x",1)),)))
        bids,top = r.rank(cells,x)
        self.assertEqual([z.index for _,_,z in top],list(range(16)))
        self.assertEqual([z.index for _,_,z in bids],list(range(4)))
        self.assertEqual(r.rank(cells,r.p.features("apple")),( [],[] ))


    def test_counts(self):
        receipt = json.loads((r.p.HERE/"calc_transfer.json").read_bytes())
        self.assertEqual([receipt[k] for k in ("questions","bodies","multi","pairs","identical")],[1000,1000,0,0,0])
        self.assertTrue(receipt["transfer"])
        self.assertFalse(receipt["production"] or receipt["expansion"])
        for k in ("full","body"):
            z = receipt[k]["methods"]
            for row in z.values():
                self.assertEqual(row["new"]-row["lost"],row["correct"]-z["nearest"]["correct"])
                self.assertLessEqual(row["correct"],z["oracle_union"]["correct"])
        self.assertEqual([receipt["full"]["methods"][k]["correct"] for k in
                         ("human","shared","nearest","write","linear","residual","vote","oracle5","oracle_union")],
                         [20,13,18,24,23,24,18,53,165])

    @unittest.skipUnless(os.getenv("TRANSFER_SEALS"),"public choices")
    def test_sealed(self):
        receipt = json.loads((r.p.HERE/"calc_transfer.json").read_bytes())
        for name,h in receipt["sealed"].items():
            raw = (r.Path(os.environ["TRANSFER_SEALS"])/(name+".json")).read_bytes()
            self.assertEqual(r.sha256(raw).hexdigest(),h)
            self.assertEqual(len(json.loads(raw)),1000)


if __name__=="__main__":
    unittest.main()
