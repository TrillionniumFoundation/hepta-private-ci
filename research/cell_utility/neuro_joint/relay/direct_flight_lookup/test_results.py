from unittest import TestCase
import json
from .run import HERE,TARGET,lock,digest
from .policy import KEYS,MODES
from .report import stats


class Recorded(TestCase):
    def test_bills(self):
        data,baseline = [json.loads((d/"results.json").read_bytes()) for d in (HERE,TARGET)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["target"],digest(baseline))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],baseline[role]["physical"])
            panels,prior = [v[role]["observed"]["panels"] for v in (data,baseline)]
            self.assertEqual(len(panels),17)
            for p,b in zip(panels,prior,strict=True):
                for key in KEYS:
                    rows = p["methods"][key]
                    self.assertEqual(set(rows),set(MODES))
                    full = b["methods"][key]["broadcast"]["record"]
                    for mode,q in rows.items():
                        e,w,z,n,lost = q["record"]
                        info = q["info"]
                        asked = info.get("queries",0)
                        self.assertEqual(w,q["base"][1]+sum(info.get(k,0) for k in ("request","response","ack")))
                        self.assertEqual(z,q["base"][2]+info.get("writes",0))
                        self.assertEqual(info.get("writes",0),asked*(1 if mode=="missing" else 3))
                        self.assertLessEqual(asked,info.get("eligible",0))
                        if mode=="wrong":
                            self.assertEqual(q["base"],b["methods"][key]["wrong"]["record"])
                            self.assertEqual(q["missed"],(full[0]&~e).bit_count())
                        else:
                            self.assertEqual(e,full[0])
                            self.assertEqual(q["base"][1],full[1]-info.get("saved",0))
                        if mode in ("stale","late","missing"):
                            self.assertEqual(q["base"],full)
                            self.assertEqual(info.get("fallback",0),asked)
                        if mode.startswith("safe"):
                            fee = int(mode[4:])
                            self.assertLessEqual(w+fee*z,full[1]+fee*full[2])
                    self.assertEqual(rows["late"]["record"],rows["stale"]["record"])
                    self.assertEqual(rows["ask"]["base"],rows["buyer"]["record"])
            for key in KEYS:
                q = [stats(panels,key,"safe"+str(c))[1].get("queries",0) for c in (0,8,32)]
                self.assertTrue(q[0]>=q[1]>=q[2])
