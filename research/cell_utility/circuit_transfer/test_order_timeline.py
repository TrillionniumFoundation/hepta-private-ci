from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
import order_timeline as q

R = json.loads(Path(__file__).with_name("order_timeline.json").read_bytes())
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


class Timeline(unittest.TestCase):
    def test_cache(self):
        rows = []
        for h in range(4):
            for i in range(5):
                path = tuple(("ab","ba","bca","ac")[((i+1)*h+i)%4])
                rows.append(q.u.Record(i%4,"train" if i==4 else str((i+h)%3),h,i%2,
                                       frozenset(["t"]),path,(i%2,)*len(path)))
        split = [{"train"},set(),{"0","1","2"}]
        def original(order):
            z = q.v.generate([replace(r,number=order.index(r.number)) if r.group!="train" else r
                              for r in rows],split)
            return [[i,n,y] for (i,n),y in sorted(z.items())]
        actual = list(q.all_orders(rows,split,original(q.ORDERS[0])))
        self.assertEqual(len(actual),24)
        for order,table in actual:
            self.assertEqual(table,original(order))

    def test_rollup(self):
        self.assertEqual(set(R["orders"]),{"".join(map(str,a)) for a in q.ORDERS})
        self.assertEqual(q.summarize(R["orders"]),R["summary"])
        self.assertEqual([R["summary"][k] for k in ("positive","beats_local","passed")],[24,14,7])
        self.assertEqual(R["summary"]["all"]["value"],[8,40.5,64])
        self.assertEqual(R["summary"]["unseen"]["value"],[-2,0.0,3])
        for x in R["orders"].values():
            s = x["shared"]
            self.assertEqual(x["passed"],s["all"][6]>max(0,x["local"]["all"][6]) and
                             s["unseen"][6]>=0 and all(v[6]>=0 for v in s["domains"].values()))
            for name in ("local","shared"):
                v = x[name]
                self.assertEqual(v["all"],list(map(sum,zip(*v["domains"].values(),strict=True))))
                self.assertEqual(v["all"],[a+b+c for a,b,c in zip(v["unseen"],v["others"],v["repeat"],strict=True)])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
