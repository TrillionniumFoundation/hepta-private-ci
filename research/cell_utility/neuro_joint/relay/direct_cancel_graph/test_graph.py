from collections import Counter
from unittest import TestCase
from ..direct_cancel_read.task import Case
from ..direct_cancel_cells.model import loss
from .edges import (CELLS,SINGLE,profiles,exchange,choose,charges,
                    predict,transfer,merge,summarize)
from .replay import allowed,tally,summarize_users


class Test(TestCase):
    def test_wire(self):
        zero = summarize({})
        for size in (0,1,65535):
            data = dict(zero)
            data["1"] = size,0,0
            self.assertEqual(transfer(data,12),(data,46))
        with self.assertRaises(ValueError):
            transfer({"1":(0,0,0)},7)
        received,traffic = exchange([zero]*8,1)
        self.assertEqual(traffic,2576)
        for row in received:
            self.assertEqual(row,[zero]*8)
        plan = choose(received[0],[])
        self.assertEqual((plan["learned"],plan["optional"],plan["large"]),(1,0,1))
        self.assertEqual(charges([plan]*8)["optional"],dict(pilot=2576,refit=0,edges=0))

    def test_synthetic_donor(self):
        key = ("F","2024-05-14")
        departed = summarize({key:"flying"})
        untouched = summarize({key:"available"})
        single = Case((key,),1,False,False,False)
        row = [untouched,untouched,departed]+[untouched]*5
        plan = choose(row,[(single,"refer")])
        self.assertEqual(plan["learned"],2)
        self.assertEqual(plan["optional"],2)
        self.assertEqual(plan["large"],1)
        self.assertEqual(choose(row,[(single,"decline")])["learned"],1)
        # Repeating the same key across sites changes both smoothing and probabilities.
        self.assertNotEqual(predict(single,merge([departed,departed])),predict(single,departed))
        self.assertTrue(allowed(key,"full"))
        self.assertNotEqual(allowed(key,"0"),allowed(key,"1"))

    def test_random_is_a_decision_lottery(self):
        zero = summarize({})
        key = ("F","2024-05-14")
        case = Case((key,),1,False,False,False)
        a,b = summarize({key:"flying"}),summarize({key:"available"})
        received = [zero,a]+[b]*6
        plan = choose(received,[(case,"confirm")])
        rules = profiles(received,a,plan)
        rows = {k:predict(case,v) for k,v in rules.items()}
        c = Counter()
        for _ in range(2):
            tally(c,rows,"refer",False)
        expected = sum(loss(rows[name],"refer") for name in SINGLE)/7
        mixture = tuple(sum(rows[name][i] for name in SINGLE)/7 for i in range(3))
        self.assertGreater(expected,loss(mixture,"refer"))
        self.assertEqual(c["random/loss"],expected*2)
        self.assertEqual(c["matched/loss"],c["local/loss"])
        self.assertEqual(summarize_users({1:c})[0]["tasks"],2)

    def test_orientation_and_order(self):
        tables = []
        for i in CELLS:
            x = summarize({})
            x["3"] = (i,0,0)
            tables.append(x)
        received,_ = exchange(tables,9)
        for i,row in enumerate(received):
            self.assertEqual([x["3"][0] for x in row],[(i-j)%8 for j in CELLS])
            self.assertEqual(merge(row),merge(list(reversed(row))))
            self.assertEqual(sum(merge(row)["3"]),28)
