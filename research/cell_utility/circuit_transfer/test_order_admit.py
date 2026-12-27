from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest

import order_admit as a

HERE = Path(__file__).resolve().parent
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def vote(s,*xs):
    return a.Bid(F(s),tuple(sorted(a.Counter(xs).items())))


class Admission(unittest.TestCase):
    def test_relative(self):
        weak = vote("1/2","a")
        ambiguous = vote("1","b","b","z")
        other = vote("2/3","b")
        q = a.policies("a",weak,[ambiguous,other])[0]
        self.assertEqual(q["clean"],"a")
        self.assertEqual(q["double"],"b")
        self.assertEqual(q["strict"],"b")
        self.assertEqual(q["exact"],"b")
        equal = a.policies("a",vote("1","a"),[vote("1","b"),vote("1","b")])[0]
        self.assertEqual(equal["clean"],"a")
        self.assertEqual(equal["double"],"a")
        self.assertEqual(equal["agree"],"b")
        self.assertEqual(a.policies("a",weak,[other])[0]["clean"],"b")

    def test_brute(self):
        bank = [vote("0"),vote("1/2","z"),vote("2/3","x"),vote("2/3","y"),
                vote("1","x"),vote("1","y"),vote("1","x","y")]
        for own,*peers in product(bank,repeat=4):
            q,key,space = a.policies("x",own,peers)
            self.assertEqual((q,key,space),a.policies("x",own,list(reversed(peers))))
            self.assertTrue(set(q.values())<=space)
            better = [p for p in peers if p.value>own.value and p.value>=F(2,3)]
            top = max([r.value for r in better],default=0)
            labels = {k for r in better if r.value==top for k,n in r.labels}
            self.assertEqual(q["clean"],next(iter(labels)) if len(labels)==1 else "x")

    def test_fold(self):
        def row(t,h,g,text,target):
            return a.u.Record(t,g,h,0,frozenset(text),tuple(target),(0,0))
        bank = [row(0,1,"init","a","ab")]
        rows = [row(0,1,"b","aa","cd"),row(0,0,"a","bb","ab"),row(1,0,"z","aa","cd")]
        q = a.fold(bank,rows,0)
        self.assertEqual(q,a.fold(bank,rows[::-1],0))
        self.assertEqual(q["summary"]["all"]["clean"],[2,2,1,1,0])
        self.assertEqual(q["without"]["1"][3],1)
        self.assertEqual(q["info"]["unseen"][0],2)
        self.assertEqual(q["events"][0],a.fold(bank,rows[:2],0)["events"][0])
        self.assertEqual(a.combine([q])["worst"]["clean"],1)

    @unittest.skipUnless(all(ARGS),"public archives")
    def test_replay(self):
        data,events = a.report(*map(Path,ARGS))
        self.assertEqual(data,json.loads((HERE/"order_admit.json").read_bytes()))
        self.assertEqual(events,json.loads((HERE/"order_admit_events.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
