from fractions import Fraction
from itertools import permutations
from unittest import TestCase
from .relay import read,HERE


class ReceiptTotals(TestCase):
    def test_ordinal(self):
        p=read(HERE/"peer_results.json")
        h=read(HERE/"heads.json")
        c=read(HERE/"actions.json")
        self.assertEqual(h["roots"],c["roots"])
        self.assertEqual(sum(x["rows"] for x in c["answers"].values()),46987)
        self.assertEqual(sum(h["sources"]["rows"]),190147)
        self.assertEqual(len(h["sources"]["blocks"]),20)
        a=read(HERE/"attribution.json")
        for i in range(5):
            masks=(0,1<<i,(1<<i)|(1<<((i-1)%5)),31,31^(1<<i))
            self.assertEqual(h["roots"][str(i)],[a["roots"][m] for m in masks])
            for k,m in zip(("prior","local","ring","full","omit"),masks,strict=True):
                v=p["nodes"][str(i)][k]
                for col,key in [("complete","complete"),("calls_correct","api_correct"),
                                ("correct","correct"),("negative_false_calls","false_calls")]:
                    want=(-1 if key=="false_calls" else 1)*v[key]
                    self.assertEqual(a["statistics"][col]["tables"][i][m],want)

    def test_orders(self):
        x=read(HERE/"attribution.json")["statistics"]["complete"]
        rows=x["tables"]
        def value(s):
            return sum(z[s]-z[0] for z in rows)
        reachable={0}
        rising={0}
        costs=[]
        means=[Fraction(0) for _ in range(5)]
        for order in permutations(range(5)):
            valid=True
            loss=0
            s=0
            for k in order:
                y=s|1<<k
                means[k]+=Fraction(value(y)-value(s),120)
                loss=max(loss,max(z[0]-z[y] for z in rows))
                valid=valid and all(z[y]>=z[s] for z in rows)
                if valid:
                    rising.add(y)
                if loss==0:
                    reachable.add(y)
                s=y
            costs.append(loss)
        self.assertEqual(x["aggregate"]["order_mean"],list(map(str,means)))
        self.assertEqual(x["path"]["minimum_loss"],min(costs))
        for field,s in [("monotone",rising),("no_prefix_loss",reachable)]:
            self.assertEqual(x["path"][field]["count"],len(s))
            self.assertEqual(x["path"][field]["net"],max(map(value,s)))
        self.assertEqual(len(x["edges"]),80)
        for k,s,n,w,l in x["edges"]:
            self.assertFalse(s&(1<<k))
            self.assertEqual(n,value(s|1<<k)-value(s))
            self.assertEqual(n,w-l)
