from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase
from .service import QUOTAS,PRIMARY,ORDERS
from .run import HERE,lock
from .evaluate import SCOPES,READ,UNIT,BYTE,VIEWS,GROUPS,TAGS


class TestResults(TestCase):
    def setUp(self):
        source = (HERE/"selection.json").read_bytes()
        chosen = json.loads(source)
        self.assertEqual(chosen["source"],lock())
        self.receipts = chosen["receipts"]
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["selection"],sha256(source).hexdigest())
        self.result = result["evaluation"]
        self.rows = self.result["scenarios"]
        self.assertEqual(self.result["tags"],list(TAGS))
        self.assertEqual(len(self.receipts),36)
        self.assertEqual(self.result["audit_calls"],22208)
        self.assertEqual(self.result["primary"],PRIMARY)
        self.assertEqual(len(self.rows),8)

    def test_charges(self):
        successes = []
        for tag,group in self.rows.items():
            order,scope = tag.split("/")
            side = SCOPES[scope]
            self.assertIn(order,ORDERS)
            have = 0
            for k in QUOTAS:
                row = group[str(k)]
                counts,wire = row["counts"],row["wire"]
                events = [self.receipts[f"{order}/{name}/{k}"] for name in side]
                self.assertLessEqual(have,counts["paid"])
                have = counts["paid"]
                self.assertLessEqual(have,len(side)*16*k)
                self.assertEqual(have,sum(e["local"]["calls"] for e in events))
                self.assertEqual(wire,sum(e["sync"]["bytes"] for e in events))
                for e in events:
                    self.assertEqual(e["local"]["purchases"],e["sync"]["purchases"])
                    self.assertEqual(e["local"]["bytes"],0)
                for g in GROUPS:
                    self.assertEqual(counts[g],sum(row["pairs"][g]))
                self.assertEqual(row["pairs"]["later"],[0,counts["later"],0])
                for g in VIEWS:
                    loss = row["loss"][g]
                    entry = row["views"][g]
                    self.assertEqual(entry["local_net"],loss[-2]-loss[-1]-wire*BYTE)
                    for i,arm in enumerate(("local","sync")):
                        bill = entry["by_rule"][arm]
                        total = have*READ+i*wire*BYTE
                        self.assertEqual(bill["service"],2*UNIT*counts[g]-loss[-2+i]-total)
                        for j,c in enumerate(TAGS[:-2]):
                            self.assertEqual(bill["equal"][c],loss[j]-loss[-2+i])
                            self.assertEqual(bill["net"][c],bill["equal"][c]-total)
                        net = bill["net"]["default"]
                        self.assertEqual(bill["census_net"],net-len(side)*2000*READ)
                        self.assertEqual(bill["pay_missing"],net-counts["unverified"]*READ if g=="all" else None)
                if k==PRIMARY:
                    successes.append(all(min(v["local_net"],v["by_rule"]["sync"]["net"]["default"])>0
                                         for v in row["views"].values()))
                    self.assertEqual(row["success"],successes[-1])
        self.assertEqual(self.result["success"],all(successes))

    def test_partitions(self):
        for order in ORDERS:
            for k in QUOTAS:
                def read(s):
                    return self.rows[f"{order}/{s}"][str(k)]
                x,y,z = map(read,("side0","side1","combined"))
                for g in GROUPS:
                    self.assertEqual(z["counts"][g],x["counts"][g]+y["counts"][g])
                    for field in ("loss","pairs"):
                        self.assertEqual(z[field][g],[a+b for a,b in zip(x[field][g],y[field][g],strict=True)])
                self.assertEqual(read("full")["counts"]["all"],5552)
                self.assertEqual(z["counts"]["all"],5552)
                self.assertEqual(z["loss"]["all"][:-2],read("full")["loss"]["all"][:-2])
                for g in VIEWS:
                    a,b,c = [F(*v["views"][g]["constant_ceiling"]) for v in (x,y,z)]
                    self.assertEqual(a+b,c)
                    self.assertGreaterEqual(c,0)
