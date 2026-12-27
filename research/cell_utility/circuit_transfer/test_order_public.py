import itertools
import json
import os
from pathlib import Path
import unittest
import order_public as p

PUBLIC = json.loads(Path(__file__).with_name("order_public.json").read_bytes())
FOLDER = os.environ.get("ORDER_ARCHIVE")


class PublicOrder(unittest.TestCase):
    def test_counters(self):
        self.assertFalse(PUBLIC["actual_execution"])
        totals = p.aggregate(PUBLIC["details"])
        self.assertEqual(totals,PUBLIC["summary"])
        for d in ("airline","retail"):
            by_method = totals[d]["full"]
            for r in by_method.values():
                self.assertEqual(r["tasks"],r["cert"]+r["cycle"])
                self.assertLessEqual(r["missing"],r["cycle"])
            self.assertEqual(totals[d]["edges"],36)
            self.assertEqual(totals[d]["paths"][0][1],0)
        self.assertEqual([totals["retail"]["full"][k]["cert"] for k in p.MODES],[36,5,0])

    def test_cyclic(self):
        goal = ("a","b","c")
        missing = [("a","b"),("b","c")]
        cycle = missing+[("c","a")]
        for bank in (missing,cycle,[goal],[goal,goal[::-1]]):
            votes = p.directions(bank,"all")
            absent,plan,selected,loss = p.infer(goal,votes)
            valid = []
            opts = []
            for route in itertools.permutations(goal):
                if all(votes[a,b] for a,b in itertools.combinations(route,2)):
                    valid.append(route)
                opts.append((sum(votes[b,a]>votes[a,b] for a,b in itertools.combinations(route,2)),route))
            self.assertEqual(plan,min(valid,default=None))
            self.assertEqual((loss,selected),min(opts))
            self.assertEqual(absent,bank==missing)
        row,_ = p.score([goal],[goal],"adjacent")
        self.assertEqual((row["known_set"],row["cert"]),(1,0))

    def test_inventory(self):
        for groups,k in [([],"empty"),(["a"],"one"),(["a","b"],"eligible"),
                         (["a","a"],"repeated"),(["aa","b"],"parallel")]:
            calls = [dict(role="assistant",tool_calls=[dict(name=s) for s in g]) for g in groups]
            self.assertEqual(p.classify(dict(messages=calls))[0],k)

    @unittest.skipUnless(FOLDER,"original public simulator data")
    def test_source(self):
        self.assertEqual(p.report(FOLDER),PUBLIC)


if __name__=="__main__":
    unittest.main()
