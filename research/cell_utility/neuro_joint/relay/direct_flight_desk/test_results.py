from unittest import TestCase
import json
from .run import HERE,RANKED,QUERY,lock,digest
from .report import KEYS,get,summary
from .transit import KINDS,FIELDS


class Ledger(TestCase):
    def test_control(self):
        data,old,query = [json.loads((d/"results.json").read_bytes()) for d in (HERE,RANKED,QUERY)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["ranked"],digest(old))
        self.assertEqual(data["query"],digest(query))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],old[role]["physical"])
            panels,controls,addresses = [d[role]["observed"]["panels"] for d in (data,old,query)]
            self.assertEqual(len(panels),17)
            for panel,prior,external in zip(panels,controls,addresses,strict=True):
                self.assertEqual(panel["pre_exercise"],prior["pre_exercise"])
                for key in KEYS:
                    m = panel["methods"][key]
                    self.assertEqual(set(m["methods"]),set(KINDS))
                    for q,name in (("full","broadcast"),("unicast","buyer")):
                        self.assertEqual(m[q],prior["methods"][key][name]["record"])
                    lookup = external["methods"][key]["ask"]
                    info = lookup["info"]
                    count = info.get("queries",0)
                    self.assertEqual(m["external"][1]-m["unicast"][1],
                                     sum(info.get(n,0) for n in ("request","response","ack")))
                    self.assertEqual(m["external"][2]-m["unicast"][2],3*count)
                    for i in range(1,8):
                        for name in KINDS:
                            row = get(panel,key,name,i)
                            self.assertEqual(len(row),len(FIELDS))
                            self.assertEqual(row[7],count)
                            self.assertEqual(row[6],0 if name=="missing" else info.get("response",0))
                            self.assertEqual(row[8],count*(2 if name=="now" else int(name!="missing")))
                            self.assertEqual(row[9],count if name in ("now","next","wrong") else 0)
                            self.assertLessEqual(row[10]+row[11],count)
                            if name!="wrong":
                                self.assertEqual(row[0],m["full"][0])
                                self.assertEqual(row[1],m["full"][1]-row[5]+row[6]+row[7])
                                self.assertEqual(row[2],m["full"][2]+row[8])
                            else:
                                self.assertEqual(row[0]&~m["full"][0],0)
                        now,later = [get(panel,key,name,i) for name in ("now","next")]
                        self.assertEqual(now[1],later[1])
                        self.assertEqual(now[2],later[2]+count)
                        self.assertEqual(get(panel,key,"stale",i),get(panel,key,"late",i))
                        self.assertEqual(get(panel,key,"missing",i)[1],m["full"][1]+count)

    def test_aggregates(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            for key in KEYS:
                for i in range(1,8):
                    a = summary(panels,key,"now",i)
                    b = summary(panels,key,"next",i)
                    self.assertEqual(a[0][:2],b[0][:2])
                    self.assertEqual(a[1][0],b[1][0])
                    self.assertLessEqual(a[1][1],b[1][1])
                    self.assertLessEqual(a[1][2],b[1][2])
