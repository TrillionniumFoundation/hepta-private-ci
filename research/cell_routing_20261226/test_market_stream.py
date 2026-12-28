from fractions import Fraction as F
from itertools import product,permutations
import json
import unittest

import market_stream as m


class Prefix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state=m.load()

    def test_all_ordered_prefixes(self):
        for mode in ("fixed","joining"):
            def walk(pocket,weights,paid,level):
                if not level:
                    return 0
                count=0
                for k in m.NAMES:
                    amount=F((2,1,3)[level-1],(1,3,4)[level-1])
                    extra={**weights,k:weights[k]+amount}
                    next_port=pocket.extend(self.state[0],k,amount)
                    w,r,out,close=next_port.compute(self.state,mode,extra)
                    for i in m.IDS:
                        self.assertLessEqual(paid[i],out[i])
                        if mode=="joining":
                            g,b=i
                            for j in m.PEOPLE:
                                if not j&g:
                                    self.assertLessEqual(out[i],out[g|j,b])
                    for g in m.STATES:
                        cash=sum(out[g,p] for p in m.PEOPLE if g&p)
                        self.assertEqual(w[g]-cash,(r/2 if mode=="fixed" else 2*r) if g==9 else 0)
                    count+=1+walk(next_port,extra,out,level-1)
                return count
            self.assertEqual(walk(m.Portfolio.empty(),dict.fromkeys(m.NAMES,0),dict.fromkeys(m.IDS,0),3),399)

    def test_every_match_order_and_sides(self):
        for k,mode,offset in product(m.GOOD,("fixed","joining"),(-1,0,1)):
            q=F(m.budget(self.state[0][k]),2)+F(offset,19)
            for seq in permutations(((m.BASE,q),(k,1))):
                row=m.stream(self.state,mode,9,seq)[-1]
                self.assertEqual(F(row["loss"]),F(max(0,offset),19))

    def test_fresh_participation(self):
        cases=0
        for order in permutations(m.PEOPLE):
            steps=[(m.BASE,1)]
            for bit in order[1:]:
                steps.extend([("join",bit),("t_new","1/12"),(m.BASE,1)])
            ledger=m.stream(self.state,"joining",order[0],steps)
            totals=[F(0)]*4
            for row in ledger:
                totals=[p+F(d) for p,d in zip(totals,row["increment"],strict=True)]
                self.assertEqual(sum(totals)+F(row["reserve"]),F(row["worth"]))
                self.assertEqual(sum(map(F,row["if_stop"])),F(row["reserve"]))
            cases+=1
        self.assertEqual(cases,24)

    def test_bad_entries(self):
        for steps in [[("join",1)],[("join",3)],[("join",2),("join",2)],[(m.BASE,False)],
                      [("unknown",1)],[(m.BASE,-1)],[(m.BASE,0)],[(m.BASE,0.1)]]:
            with self.assertRaises(ValueError):
                m.stream(self.state,"joining",1,steps)
        with self.assertRaises(ValueError):
            m.stream(self.state,"fixed",1,[("join",2)])
        v,f,_,_=self.state
        data=json.loads((m.ROOT/"market_stream_basis.json").read_bytes())
        data["dev"][1][4]="200"
        with self.assertRaises(ValueError):
            m.verify(data,v,f)

    def test_receipts(self):
        cases=json.loads((m.ROOT/"market_stream_cases.json").read_bytes())
        expected=json.loads((m.ROOT/"market_stream_receipts.json").read_bytes())
        self.assertEqual([m.stream(self.state,*row) for row in cases],expected)
