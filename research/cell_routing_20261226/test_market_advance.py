from fractions import Fraction as F
from itertools import combinations_with_replacement
from collections import Counter
import json
import unittest

from market_advance import (BASE,CASES,GOOD,NAMES,PEOPLE,ROOT,STATES,budget,certificates,
                            known_end,payout,run,verify_pair)


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state=certificates()

    def test_all_future_counts(self):
        v,f,_,winners=self.state
        count=0
        for size in range(6):
            for items in combinations_with_replacement(NAMES,size):
                later=dict(Counter(items))
                for mode in winners:
                    w,r,x=known_end(*self.state,mode,later)
                    self.assertEqual(r,max(F(),-budget(w)/F(2)))
                    self.assertEqual(w[15],v[BASE][15]+sum(v[k][15] for k in items))
                    for s in STATES:
                        self.assertEqual(sum(x[s,p] for p in PEOPLE if s&p),w[s])
                count+=1
        self.assertEqual(count,792)

    def test_all_branches_at_threshold(self):
        v,f,_,winners=self.state
        for k in GOOD:
            for q in (F(1,10000),F(1),F(50000)):
                for mode in winners:
                    w,r,x=known_end(*self.state,mode,{k:q*2/budget(v[k])})
                    self.assertEqual(r,max(0,1-q))
                    self.assertEqual(budget(w),2*(q-1))

    def test_expansion_no_hidden_recall(self):
        for a,b in ((9,9),(9,11),(9,13),(9,15)):
            reply=payout(*self.state,"joining",a,b,{})
            self.assertEqual((reply["reserve"],reply["early"]["1"],reply["early"]["8"]),("2","2","0"))
            self.assertGreaterEqual(min(map(F,reply["final_extra"].values())),0)
        for mode,start,end in (("fixed",9,15),("joining",3,1),("other",1,1),("joining",0,4),
                               ("fixed",True,1),("joining",15,17)):
            with self.assertRaises(ValueError):
                payout(*self.state,mode,start,end,{})

    def test_certificate_integrity(self):
        v,f,_,_=self.state
        for mode,scale in CASES:
            for kind in ("dual","primal"):
                proof=json.loads((ROOT/"market_advance_proof.json").read_bytes())[mode+"_"+scale]
                if kind=="dual":
                    proof["dual"].clear()
                else:
                    proof["primal"][-1]="0"
                with self.assertRaises(ValueError):
                    verify_pair(v,f,mode,scale,proof)

    def test_receipts(self):
        requests=json.loads((ROOT/"market_advance_cases.json").read_bytes())
        expected=json.loads((ROOT/"market_advance_receipts.json").read_bytes())
        self.assertEqual(run(requests),expected)
        for wrong in ({BASE:-1},{BASE:True},{"garbled":"2/3"},{BASE:0.5}):
            with self.assertRaises(ValueError):
                run([{**requests[0],"future":wrong}])


if __name__=="__main__":
    unittest.main()
