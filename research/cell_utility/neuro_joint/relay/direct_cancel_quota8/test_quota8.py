from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from .service import trial,STATIC,quantize,sender,CELLS
from .evaluate import loss,panel,combine,floor,Q,READ,UNIT,BYTE


class Tool:
    def __init__(self,answers):
        self.answers = answers
        self.lookups = []

    def get_flight_status(self,a,d):
        self.lookups.append((a,d))
        return self.answers[a,d]


def single(samples):
    view = [[] for i in CELLS]
    view[sender(samples[0][0])] = samples
    return view


class TestContract(TestCase):
    def test_independent_mask(self):
        first,second,other,last = [("X",f"2024-05-{i}") for i in (12,13,15,16)]
        tool = Tool({first:"cancelled",other:"landed"})
        note,rows = trial(tool,single([first,second,other,last]),1,True)
        self.assertEqual(tool.lookups,[first,other])
        self.assertEqual(note["calls"],2)
        self.assertEqual(note["bytes"],0)
        self.assertEqual([r[-1] for r in rows],[2,None,0,None])
        self.assertEqual([r[-2] for r in rows],[(Q,0,0),quantize((8,0,1)),(Q//2,Q//2,0),(0,Q,0)])
        tool = Tool({first:"cancelled",other:"landed",second:"available",last:"cancelled"})
        self.assertEqual((note,rows),trial(tool,single([first,second,other,last]),1,True))
        tool = Tool({first:"landed",other:"cancelled"})
        b,events = trial(tool,single([first,second,other,last]),1,True)
        self.assertEqual(events[0][-2],rows[0][-2])
        self.assertNotEqual(events[1][-2],rows[1][-2])
        self.assertEqual(events[2][-2],rows[2][-2])

    def test_late(self):
        view = [[(str(i),f"2024-05-{d:02d}") for d in range(1,10)] for i in CELLS]
        tool = Tool({v[0]:"landed" if c==0 else "cancelled" for c,v in enumerate(view)})
        local,base = trial(tool,view,1,False)
        net,rows = trial(tool,view,1,True)
        self.assertEqual((local["bytes"],net["bytes"]),(0,644))
        self.assertEqual(len(tool.lookups),16)
        self.assertEqual(rows[:64],base[:64])
        self.assertNotEqual(rows[64][-2],base[64][-2])
        self.assertEqual(rows[64][-2],quantize((9,0,7)))
        terminal,short = trial(tool,[v[:8] for v in view],1,True)
        self.assertEqual(short,base[:64])
        self.assertEqual(terminal["bytes"],644)

    def test_hindsight(self):
        self.assertEqual(floor((0,0,0)),0)
        self.assertEqual(floor((1,1,2)),F(5,2))
        for row in product(range(3),repeat=3):
            for tab in STATIC.values():
                for q in tab.values():
                    actual = sum(count*loss(q,j) for j,count in enumerate(row))
                    self.assertLessEqual(floor(row)*UNIT,actual)

    def test_billing(self):
        paths = [("X","2024-05-12"),("X","2024-05-13"),("X","2024-05-18")]
        tool = Tool({paths[0]:"cancelled"})
        receipt,items = trial(tool,single(paths),1,False)
        labels = dict(zip(paths,(2,2,1),strict=True))
        records = [(k,c,p,a,a,y) for k,c,p,a,y in items]
        def charge():
            return panel(records,labels,1,dict(local=receipt,sync=receipt))
        stats = charge()
        sample = combine([stats])
        self.assertEqual(sample["counts"]["after_cap"],1)
        self.assertEqual(sample["views"]["paid"]["by_rule"]["sync"]["net"]["default"],-READ)
        self.assertEqual(sample["views"]["all"]["local_net"],0)
        later = sample["views"]["all"]["by_rule"]["local"]
        self.assertGreater(later["net"]["default"],0)
        self.assertEqual(later["pay_missing"],later["net"]["default"]-2*READ)
        stats["wire"] = 644
        self.assertEqual(combine([stats])["views"]["all"]["local_net"],-644*BYTE)
        labels[paths[0]] = 0
        with self.assertRaises(ValueError):
            charge()

    def test_zero(self):
        blank = [[] for i in CELLS]
        result,events = trial(Tool({}),blank,1,True)
        self.assertEqual((result["bytes"],result["calls"],events),(0,0,[]))
        with self.assertRaises(ValueError):
            trial(Tool({}),blank,0,True)
