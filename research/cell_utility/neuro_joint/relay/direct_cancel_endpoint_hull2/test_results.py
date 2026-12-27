import json
from hashlib import sha256
from unittest import TestCase
from .run import HERE,lock
from .bounds import SUPPORTS,enclose,situations,verify,UNIT


class Test(TestCase):
    def test_audit(self):
        data = json.loads((HERE/"audit.json").read_bytes())
        self.assertEqual(data["source"],lock())
        rows = data["rows"]
        self.assertEqual(len(rows),8)
        for order in ("fixed","reverse"):
            a,b,c,d = [rows[f"{order}/all/{name}"] for name in ("all","unseen","side0","side1")]
            self.assertEqual([r["tasks"] for r in (a,b,c,d)],[688,325,206,119])
            self.assertEqual([r["increment"] for r in (a,b,c,d)],[8372,3864,2576,1288])
            for i in range(4):
                for j in range(4):
                    for r in a,b,c,d:
                        self.assertEqual(r["floor"][i][j],r["floor"][j][i])
                        self.assertTrue(0<=r["floor"][i][j]<=2*UNIT*r["tasks"])
                    x = b["floor"][i][j]-c["floor"][i][j]-d["floor"][i][j]
                    self.assertIn(x,(0,1))

    def test_certificates(self):
        raw = (HERE/"audit.json").read_bytes()
        rows = json.loads(raw)["rows"]
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["audit"],sha256(raw).hexdigest())
        self.assertEqual(len(result["reports"]),8)
        for tag,names,endpoints,price in situations(rows):
            item = result["reports"][tag]
            self.assertEqual(item["names"],names)
            supports = item["supports"]
            self.assertEqual(len(supports),15)
            for s in SUPPORTS:
                v = supports["".join(map(str,s))]
                frames = [enclose(rows[k],s,endpoints,price) for k in names]
                bounds = verify(frames,v["weights"],v["mixture"])
                for label in bounds:
                    self.assertEqual(v[label],bounds[label])
            self.assertEqual(item["lower"],supports[item["best"]]["lower"])
            for side in ("lower","upper"):
                self.assertEqual(item[side],max(v[side] for v in supports.values()))
            if tag.startswith("all/"):
                other = result["reports"][tag.replace("all/","combined/")]
                self.assertLessEqual(item["lower"],other["upper"])
