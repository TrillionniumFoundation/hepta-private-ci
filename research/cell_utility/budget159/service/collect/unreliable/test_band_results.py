import unittest
from .band_live import sha256,pins,size,N,read,seed_at,HERE,parse,GROUPS,OWNERS,PILOT,B
from .service import reports,sensitivity


class Result(unittest.TestCase):
    def test_joint(self):
        hold=None
        for mode in ("band","narrow"):
            name=mode+"_history.json"
            h=read(HERE,name)
            self.assertEqual(h["pins"],pins())
            self.assertEqual(h["mode"],mode)
            self.assertEqual(h["seed"],seed_at(HERE/"band_seed.txt"))
            result=read(HERE,mode+"_future.json")
            self.assertTrue(result["joint"])
            self.assertEqual(result["seed"],seed_at(HERE/"band_future.txt"))
            self.assertNotEqual(h["seed"],result["seed"])
            self.assertEqual(result["history"],sha256((HERE/name).read_bytes()).hexdigest())
            self.assertEqual(result["cases"],32768)
            if hold is not None:
                self.assertEqual(hold,result["panel"])
            hold=result["panel"]
            for g,want in zip(GROUPS,(4,-4,0),strict=True):
                group=h[g]
                rows,go=parse(g,group["frames"])
                self.assertEqual(go,bool(want))
                self.assertEqual(group["arms"],reports(rows))
                self.assertEqual(sensitivity(rows),{str(want):840})
                self.assertEqual(result[g]["choices"],dict(group["arms"],informed=want))
                self.assertTrue(result[g]["joint"])
                for key in ("panel","realized"):
                    self.assertEqual(result[g]["distinct"][str(want)][key]["gain"]>0,go)
                self.assertFalse(any(obj[k] for obj in (h,result) for k in ("production","payment")))

    def test_account(self):
        check=read(HERE,"band_separation.json")
        self.assertEqual(check["prefixes"],120)
        for mode,total,losses in (("band",7642128,18),("narrow",13728307,20)):
            h=read(HERE,mode+"_history.json")
            self.assertEqual(sum(h[g]["meter"]["arrivals"] for g in GROUPS[:2]),total)
            for g in GROUPS:
                group=h[g]
                meter=group["meter"]
                go=group["advance"]
                summary=check["groups"][g]
                self.assertEqual(meter["arrivals"],summary[mode])
                self.assertEqual(summary["shared"]+summary["union"],summary["band"]+summary["narrow"])
                self.assertEqual(summary[mode+"_hits"],0)
                self.assertEqual(meter["attempts"]-meter["failed"],OWNERS*(B if go else PILOT))
                self.assertEqual(sum(m["tasks"] for m in group["members"]),meter["arrivals"])
                self.assertEqual(sum(m["max_total"]<0 for m in group["members"]),0 if go else losses)
                self.assertEqual(sum(m["at_zero"] for m in group["members"]),
                                 group["scores"]["adaptive"]["at_zero"])
                for s in group["splits"]:
                    if go:
                        self.assertEqual(s["selected"],size(s["errors"]) if mode=="band" else None)
                        self.assertGreaterEqual(s["attempts"],N)
                    else:
                        self.assertIsNone(s)
