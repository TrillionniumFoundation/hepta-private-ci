from itertools import product
from unittest import TestCase
from .clearing import FEES,DEGREE,Clearing,exchange,split
from .ledger import Prefix,READ,BYTE,LIMIT,BASES,SCHEDULES,path,separate


class Test(TestCase):
    def test_control(self):
        self.assertEqual(FEES,[56,76,76,48,20,20,20,20])
        self.assertEqual(sum(DEGREE),14)
        self.assertEqual(split(-1),[0]*7+[-1])
        self.assertEqual(split(-9),[-1]*7+[-2])
        for z in product((-1,1),repeat=8):
            receipt = exchange(z,1)
            self.assertEqual(sum(receipt.sent),336)
            self.assertEqual(receipt.confirmations,14)
            self.assertEqual(receipt.after,tuple(split(sum(z))))

    def test_confirm(self):
        a = [0,1,2,3,-11,7,-10,12]
        ledger = Clearing()
        lost = exchange(a,1,True)
        with self.assertRaises(ValueError):
            ledger.post(a,lost)
        self.assertEqual(ledger.epoch,0)
        self.assertEqual(sum(lost.sent),336)
        receipt = exchange(a,1)
        with self.assertRaises(ValueError):
            ledger.post([0]*8,receipt)
        posted = ledger.post(a,receipt)
        self.assertEqual(posted,split(sum(a)))
        with self.assertRaises(ValueError):
            ledger.post(a,receipt)

    def test_zero_and_deficit(self):
        blank = [[(0,0,0)]*8]
        no = path(blank,"local","never")
        self.assertEqual(no["realized"],0)
        self.assertEqual(no["total"],0)
        charged = path(blank,"local","close")
        self.assertEqual(charged["total"],-336*BYTE)
        self.assertEqual(charged["harms"],8)
        row = [None]*8
        a = [[(LIMIT,0,0)]+row[1:]]+[[None,(0,LIMIT,0)]+row[2:]]*2
        final = path(a,"local","close")
        self.assertGreater(final["total"],0)
        self.assertGreater(final["realized"],0)
        self.assertEqual(final["harms"],0)
        self.assertGreater(final["realized"],final["pooled"])

    def test_budgets(self):
        events = [[(i%2*LIMIT,LIMIT,0)]*(1+i%8)+[None]*(7-i%8) for i in range(40)]
        for b in BASES:
            for method,n in zip(SCHEDULES,(0,1,2,5),strict=True):
                r = path(events,b,method)
                self.assertEqual(r["extra"],336*n)
                self.assertLessEqual(r["pooled"],r["realized"])
                self.assertLessEqual(r["realized"],r["safe"])
                self.assertTrue(all(x>=y for x,y in zip(r["conservative"],r["needed"],strict=True)))
                if b!="local":
                    self.assertGreaterEqual(r["pooled"],5320*READ)

    def test_pathwise(self):
        rows = list(product((-1,0,1),repeat=2))
        for first,second in product(rows,repeat=2):
            v = Prefix()
            for j,row in enumerate((first,second)):
                v.post(list(row)+[0]*6,[j])
            self.assertEqual(v.reserve[:2],[max(0,-a,-a-b) for a,b in zip(first,second,strict=True)])
            self.assertEqual(v.pool,max(0,-sum(first),-sum(first)-sum(second)))

    def test_no_cross_subsidy(self):
        positive = path([[(0,LIMIT,0)]*8],"local","close")
        negative = path([[(0,0,0)]*8],"local","close")
        result = separate([positive,negative])
        self.assertGreater(result["total"],0)
        self.assertFalse(result["feasible"])
        self.assertGreater(result["min_external"],0)
