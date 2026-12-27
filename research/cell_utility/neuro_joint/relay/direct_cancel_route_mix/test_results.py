from collections import Counter
from fractions import Fraction as F
import json
from unittest import TestCase
from .game import verify
from .lottery import catalogue,decode,restore,game,draw,MODES
from .run import HERE,lock,prior


class Test(TestCase):
    def verify_certificate(self,games,item):
        p,y,v = restore(item),list(map(decode,item["outages"])),decode(item["value"])
        verify(games,p,y,v)
        self.assertEqual(len(item["trees"]),len(p))
        self.assertGreaterEqual(item["work"]["active"],len(p))

    def test_certificates(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["source"],lock())
        self.assertEqual(json.loads((HERE/"fit.json").read_bytes())["training"],r["training"])
        old = prior("branch/fit.json")["learned"]
        codes = catalogue()
        for name,values in r["training"].items():
            for mode,fit in values.items():
                self.verify_certificate([game(codes,fit["gains"])],fit["training"])
                self.assertEqual(fit["ledger"],old[name]["costs"][mode])
                table = {(i,):F(n,256) for i,n in fit["tickets"]}
                counts = Counter(draw(table,j) for j in range(256))
                self.assertEqual(sum(counts.values()),256)
                self.assertEqual({k:F(v,256) for k,v in counts.items()},table)
                self.assertGreaterEqual(decode(fit["training"]["value"]),fit["pure"])
        source = prior("cuts/results.json")["evaluation"]["panels"]
        branch = prior("branch/results.json")["evaluation"]["panels"]
        for tag,row in r["held"].items():
            tasks = [tag] if not tag.endswith("/unseen") else [tag[:-6]+"side0",tag[:-6]+"side1"]
            games = [game(codes,source[t]["masks"]) for t in tasks]
            self.verify_certificate(games,row["mixed"])
            self.assertGreaterEqual(decode(row["mixed"]["value"]),row["deterministic"]["oracle"])
            allowance = int(len(tasks)==2)
            self.assertLessEqual(abs(branch[tag]["bounds"]["oracle"]-row["deterministic"]["oracle"]),allowance)
            for name,raw in row["controls"].items():
                values = branch[tag]["arms"][name]["absolute"]["gains"]
                self.assertTrue(all(abs(a-b)<=allowance for a,b in zip(values,raw,strict=True)))
            for item in row["trained"].values():
                a = item["absolute"]
                self.assertGreaterEqual(decode(a["fixed"]),decode(a["after"]))
                for name,d in item["paired"].items():
                    self.assertGreaterEqual(decode(d["fixed"]),decode(d["after"]))
                    self.assertEqual(list(map(decode,d["by_link"])),
                                     [decode(x)-z for x,z in zip(a["by_link"],row["controls"][name],strict=True)])