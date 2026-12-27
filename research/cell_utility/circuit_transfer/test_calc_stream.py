import json
import os
import unittest
from fractions import Fraction as F
from pathlib import Path
import calc_stream as s

p = s.p


class Replay(unittest.TestCase):
    def test_prompt_only(self):
        rows = [b'excluded',b'{"question":"four \\"five\\" 3","answer":<never parsed>']
        self.assertEqual(s.queries(rows),['four "five" 3'])
        with self.assertRaises(ValueError):
            s.queries([b'',b'{"answer":"first","question":"last"}'])

    def test_seal(self):
        questions = ["4 red and 5 blue"]*16
        def go(change):
            seen = []
            def seal(b,x):
                self.assertEqual(len(seen),b)
                seen.append(p.digest(x))
            def resolve(j,k,q):
                self.assertEqual(len(seen),j//2+1)
                if change and j==4:
                    return F(20),"<<4*5=20>> A: 20"
                return F(9),"<<4+5=9>> A: 9"
            s.stream(questions,s.Cell(-1),resolve,seal)
            return seen
        a,b = go(False),go(True)
        self.assertEqual(a[:3],b[:3])
        # For the changed source, a different correct lesson can influence a later policy,
        # but never before the sealed boundary. Here the earlier identical feature wins.
        self.assertEqual(len(a),8)

    def test_feedback_delay(self):
        def run(invert):
            seals = []
            def reveal(i,k,text):
                if i==0 and invert:
                    return F(20),"<<4*5=20>> A: 20"
                return F(9),"<<4+5=9>> A: 9"
            s.stream(["4 and 5"]*8,s.Cell(-1),reveal,lambda b,out:seals.append(p.digest(out)))
            return seals
        a,b = run(False),run(True)
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(a[1],b[1])

    def test_do_not_modify_seal(self):
        with self.assertRaises(ValueError):
            s.stream(["4 and 5"]*8,s.Cell(-1),lambda *a:None,lambda b,out:out.clear())

    def test_end_of_stream(self):
        report = json.loads((p.HERE/"calc_stream.json").read_bytes())
        self.assertEqual(sum(x["ok"] for x in report["accepted"]),455)
        self.assertEqual(sum(report["rounds"][-1]["before"]),396)
        self.assertEqual([r["shared"][3]-r["local"][3] for r in report["receivers"]],[5,7,4,6])

    def test_merge(self):
        cells = [s.Cell(k) for k in range(4)]
        feat = p.features("four green apples and five pears")
        program = p.compile_trace(feat,"<<4*5=20>>",F(20))
        for k in (2,1):
            cells[k].add(s.unit(k,k,feat,program))
        out = s.choices(8,feat,cells,s.Cell(-1))
        self.assertEqual(out["shared"].owner,1)
        self.assertEqual(out["drop1"].owner,2)
        self.assertIsNone(out["local"])
        other = p.features("seven bright moons beyond five rivers")
        self.assertIsNone(s.merge([c.bid(other) for c in cells]))

    @unittest.skipUnless(os.getenv("ARITHMETIC_ROOT") and (p.HERE/"calc_stream.json").exists(),"locked replay")
    def test_all(self):
        self.assertEqual(s.report(os.environ["ARITHMETIC_ROOT"]),
                         json.loads((p.HERE/"calc_stream.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
