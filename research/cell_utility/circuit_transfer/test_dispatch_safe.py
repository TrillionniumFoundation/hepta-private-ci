from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import unittest

import dispatch_safe as s
from dispatch_safe import d,HERE,w


class Ref:
    def call(self,p,k):
        return s.guarded(p,k)


class Safeguard(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((HERE/"dispatch_safe.json").read_bytes())

    def test_cases(self):
        v = s.controls(Ref())
        self.assertEqual(v,self.report["guard"])
        self.assertEqual(v,dict(valid=1480,invalid=19,fallback=451,changed=176,changed_action=151))

    def test_margins(self):
        x = 2**24
        for n in (1,2,24):
            a = [[x]*19 for _ in range(n)]
            self.assertEqual(Ref().call(d.frame(a,[]),5)[0],0)
            if n>1:
                a[0][1] = x-1
                self.assertEqual(Ref().call(d.frame(a,[]),5),(3,bytes([165]*5)))
            for row in a:
                row[1] = x-1
            code,value = Ref().call(d.frame(a,[]),5)
            self.assertEqual((code,value[0]),(0,1))

    def test_report(self):
        v = self.report
        self.assertEqual(v["compile"]["source"],sha256((HERE/"dispatch_checked.hia").read_bytes()).hexdigest())
        self.assertEqual(v["jobs"],json.loads((HERE/"dispatch_native.json").read_bytes())["deployed"])
        self.assertEqual(v["frames"],165)
        for columns in zip(*(r["order"] for r in v["time"]),strict=True):
            self.assertEqual(Counter(columns),Counter("HFGI"*2))
        for r in v["time"]:
            self.assertTrue(all(r["cost"]["H"][0]<r["cost"][k][0] for k in "FGI"))

    @unittest.skipUnless(all(os.getenv(k) for k in ("HIA","CC_HIA","SHOW80")),"pinned HIA")
    def test_live(self):
        v = s.run(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]),
                  Path(os.environ["SHOW80"])/"pub80a")
        self.assertEqual(v,{k:a for k,a in self.report.items() if k!="time"})


if __name__=="__main__":
    unittest.main()
