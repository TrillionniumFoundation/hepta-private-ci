from itertools import product
import json
from pathlib import Path
import unittest

from byte_cell import train
from owner_balance import OLD,assign
from owner_route import Deployment
from massive_data import checked


class Balance(unittest.TestCase):
    def test_exact_pairs_ties_and_demand_bound(self):
        keys=[bytes((0,i)) for i in range(6)]
        pairs={k:(1,0) if i%2 else (2,3) for i,k in enumerate(keys)}
        for sequence in product((1,3,11),repeat=6):
            demand=dict(zip(keys,sequence,strict=True))
            result=assign(pairs,demand)
            self.assertEqual(result,assign(dict(reversed(pairs.items())),demand))
            total=[0]*4
            for key,(a,b) in result.items():
                self.assertEqual({a,b},set(pairs[key]))
                total[a]+=demand[key]
            for i,group in ((0,sequence[1::2]),(2,sequence[::2])):
                self.assertLessEqual(abs(total[i]-total[i+1]),max(group))
        self.assertEqual(assign({},{}),{})

    def test_fixed_membership_and_freeze(self):
        table=train(["one","two","two","three","four","π§"])
        held={}
        def save(pairs,demand):
            held.update(assign(pairs,demand))
            return held
        new=Deployment(table,save)
        old=Deployment(table)
        held.clear()
        self.assertEqual(old.storage,new.storage)
        self.assertEqual([s.keys for s in old.servers],[s.keys for s in new.servers])
        self.assertEqual(new.version,Deployment(table,assign).version)
        self.assertNotEqual(new.version,old.version)
        with self.assertRaisesRegex(ValueError,"replicas moved"):
            Deployment(table,lambda pairs,demand:{})
        with self.assertRaisesRegex(ValueError,"replicas moved"):
            Deployment(table,lambda pairs,demand:{k:(a,(b+2)%4) for k,(a,b) in pairs.items()})

    def test_record(self):
        root=Path(__file__).resolve().parent
        baseline=checked(root/"owner_report.json",OLD)
        report=json.loads((root/"owner_balanced.json").read_bytes())
        current=report["comparison"]
        self.assertTrue(report["meets"])
        self.assertEqual(report["previous"],OLD)
        self.assertEqual(current["tests"],788643)
        self.assertEqual(current["storage"],baseline["storage"])
        self.assertEqual(current["replacements"][0]["storage"],baseline["replacements"][0]["storage"])
        self.assertEqual(set(current["scenarios"]),set(baseline["scenarios"]))
        for name,panels in current["scenarios"].items():
            for group,stats in panels.items():
                old=baseline["scenarios"][name][group]
                for k in set(old)-{"loads","peak_share"}:
                    self.assertEqual(old[k],stats[k])
                self.assertEqual(sum(stats["loads"]),stats["remote"])
                if name.startswith("offline"):
                    self.assertEqual(stats["loads"][int(name[-1])],0)
                if name=="normal":
                    self.assertLessEqual(max(stats["loads"])*5,stats["remote"]*2)
                    self.assertGreater(old["peak_share"],.4)


if __name__=="__main__":
    unittest.main()
