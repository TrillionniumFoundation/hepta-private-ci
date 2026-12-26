from unittest import TestCase
import json
from .run import HERE,FIXED,lock,digest
from .bank import MODES
from .report import summary


class Recorded(TestCase):
    def test_rows(self):
        data,fixed = [json.loads((d/"results.json").read_bytes()) for d in (HERE,FIXED)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fixed"],digest(fixed))
        for role in ("original","exchanged"):
            p,q = data[role],fixed[role]
            self.assertEqual(p["physical"],q["physical"])
            panels = p["observed"]["panels"]
            self.assertEqual(len(panels),17)
            for a,b in zip(panels,q["observed"]["panels"],strict=True):
                base = a["base"]
                self.assertEqual(base,b["methods"]["matched"]["records"][255])
                self.assertEqual(a["wire"]["writes"],154)
                self.assertEqual(a["wire"]["bitmap"],11165)
                self.assertEqual(a["wire"]["list"],308+2*a["wire"]["entries"])
                for k,row in a["diagnostic"].items():
                    n,s,c,both,present,different,assigned,hot = row
                    self.assertEqual(n,base[3])
                    self.assertTrue(0<=assigned<=different<=present<=both<=min(s,c)<=max(s,c)<=n)
                    self.assertTrue(different<=hot<=n)
                    if k.startswith("primary"):
                        self.assertEqual(hot,0)
                    else:
                        self.assertEqual(n,both)
                for k in MODES:
                    v = a["modes"][k]
                    e = v["record"][0]
                    self.assertEqual(v["lost"],(base[0]&~e).bit_count())
                    self.assertEqual(v["gain"],(e&~base[0]).bit_count())
                    n,changed,hot,tie,edges,answered,replies = v["details"]
                    self.assertEqual(n,base[3])
                    self.assertTrue(changed<=hot<=n)
                    self.assertTrue(answered<=edges<=42 and answered<=replies<=n)
                    if not k.endswith("_wrong"):
                        self.assertEqual(tie,n)
                        self.assertEqual(hot,a["diagnostic"]["all_"+k][-1])
            self.assertEqual(summary(panels[1:])[0]["writes"],2464)
