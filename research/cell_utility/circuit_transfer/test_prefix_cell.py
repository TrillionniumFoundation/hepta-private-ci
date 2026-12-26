import json
from pathlib import Path
from random import Random
from fractions import Fraction as F
import unittest
from prefix_cell import Cell,MODES,NONE,select


def amount(z,m):
    ordered = sorted(z)
    return 4*sum(z)-8*m+sum(ordered[j//20] for j in range(len(z)))


class Prefix(unittest.TestCase):
    def setUp(self):
        self.table = [[1,list(range(10)),list(range(10))] for _ in range(50)]

    def test_score(self):
        prior = json.loads(Path(__file__).with_name("prefix_priors.json").read_bytes())
        rng = Random(712)
        for table in prior.values():
            for g,entry in enumerate(table):
                for D,learn,tail,cols in MODES.values():
                    used = [rng.randrange(12) for j in range(10)]
                    gain = [rng.randrange(-220,150) if used[j] else 0 for j in range(10)]
                    values = [(F(0),1)]
                    for j in cols:
                        if used[j]<8 and j!=g//5:
                            base = F(entry[1+tail][j],entry[0])
                            val = (8*base+gain[j])/(8+used[j]) if learn else base
                            values.append((val,-j))
                    self.assertEqual(select(entry,cols,tail,learn,used,gain,8,g//5),-max(values)[1])

    def test_contract(self):
        a = Cell(self.table,20,"learn")
        for pair in ((0,5),(10,1),(True,2),(-1,0)):
            self.assertRaises(ValueError,a.request,*pair)
        self.assertRaises(ValueError,a.reply,1,1,1)
        j = a.request(0,0)
        self.assertEqual(j,9)
        self.assertRaises(ValueError,a.request,0,1)
        for wrong in ((2,1,4),(9,2,4),(9,True,2),(9,1,251),(9,1,0)):
            self.assertRaises(ValueError,a.reply,*wrong)
            self.assertEqual(a.pending,j)
        a.reply(j,0,250)
        self.assertEqual(a.potential,-6008)
        self.assertRaises(ValueError,a.reply,j,1,100)
        self.assertEqual(a.load[j],1)

    def test_all_prefixes(self):
        rng = Random(752)
        for K in (20,40,100,300,500):
            for arm,(d,_,_,_) in MODES.items():
                a = Cell(self.table,K,arm)
                z = []
                m = 0
                for n in range(1,K+1):
                    lowest = amount(z+[-250]+[0]*(K-n),m+1)
                    self.assertEqual(a.worst(),lowest)
                    i = rng.randrange(10)
                    j = a.request(i,0)
                    self.assertNotEqual(i,j)
                    self.assertLessEqual(4*max(a.load),n+3)
                    if j!=NONE:
                        m += 1
                        y,c = rng.randrange(2),rng.randrange(1,251)
                        z.append(200*y-c)
                        a.reply(j,y,c)
                    else:
                        z.append(0)
                    self.assertEqual(a.potential,amount(z+[0]*(K-n),m))
                    self.assertGreaterEqual(amount(z,m),a.potential)
                    if d is not None:
                        self.assertGreaterEqual(a.potential,-d)
                self.assertRaises(ValueError,a.request,0,0)

    def test_stop_can_worsen_unpadded_value(self):
        self.assertGreater(amount([-250],1),amount([-250]+[0]*19,1))
        self.assertEqual(amount([-250]+[0]*19,1),-6008)
