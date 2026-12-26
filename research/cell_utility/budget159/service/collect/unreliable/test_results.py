import unittest
from .service import (HERE,OWNERS,PILOT,B,OBS,parse,reports,sensitivity,GROUPS,pins,
                      read,seed_at,sha256)


class Evidence(unittest.TestCase):
    def test_receipts(self):
        h=read(HERE,"history.json")
        panel=read(HERE,"future.json")
        self.assertEqual(h["pins"],pins())
        self.assertEqual(h["seed"],seed_at(HERE/"history.txt"))
        self.assertEqual(panel["seed"],seed_at(HERE/"future.txt"))
        self.assertNotEqual(h["seed"],panel["seed"])
        self.assertEqual(panel["history"],sha256((HERE/"history.json").read_bytes()).hexdigest())
        self.assertFalse(any(d[k] for d in (h,panel) for k in ("payment","production")))
        self.assertEqual(panel["cases"],32768)
        self.assertTrue(panel["joint"])
        seen=set()
        for g,w in zip(GROUPS,(4,-4,0),strict=True):
            row=h[g]
            results=panel[g]
            rows,go=parse(g,row["frames"])
            self.assertEqual(go,row["advance"])
            self.assertEqual(go,bool(w))
            self.assertEqual(row["pipe_bytes"],OWNERS*(OBS.size+1)*(1+go))
            self.assertEqual(reports(rows),row["arms"])
            self.assertEqual(sensitivity(rows),row["sensitivity"])
            self.assertEqual(row["sensitivity"],{str(w):840})
            self.assertEqual(row["arms"]["primary"],w)
            self.assertTrue(results["joint"])
            self.assertEqual(results["choices"],dict(row["arms"],informed=w))
            meter=row["meter"]
            self.assertEqual(meter["attempts"]-meter["failed"],OWNERS*(B if go else PILOT))
            self.assertEqual(meter["total_calls"],meter["arrivals"]+6*meter["attempts"])
            a=row["scores"]["adaptive"]
            self.assertEqual(sum(u["at_zero"] for u in row["members"]),a["at_zero"])
            self.assertEqual(sum(u["tasks"] for u in row["members"]),meter["arrivals"])
            self.assertEqual(a["at_zero"]>0,go)
            self.assertEqual(a["per_task"]>0,go)
            held=results["distinct"][str(w)]
            for mode in ("panel","realized"):
                self.assertEqual(held[mode]["gain"]>0,go)
                self.assertEqual(held[mode]["completion"]>=.05,go)
            seen.update(t for t,_ in row["digests"])
        self.assertEqual(len(seen),3*OWNERS)
