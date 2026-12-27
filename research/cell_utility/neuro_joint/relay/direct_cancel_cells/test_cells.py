import unittest
from fractions import Fraction as F
from itertools import product
from types import SimpleNamespace as NS
from .model import (probabilities,key,statistics,deploy,evaluate,loss,classify,
                    packet,parse,DAY,LABELS)
from .replay import forecast


class Test(unittest.TestCase):
    def test_counts(self):
        k = key(DAY,"date")
        for d,n,c in product(range(5),repeat=3):
            direct = [("date",{k:(d,n,c)})]
            branch = [("date",{k:(d,n+c)}),("date",{k:(c,n)})]
            self.assertEqual(probabilities(DAY,direct),probabilities(DAY,branch))
            for b in (True,False):
                for obs in (None,"cancelled","landed","delayed"):
                    hidden = (DAY,"2024-05-16")
                    self.assertEqual(evaluate(b,hidden,obs,direct),evaluate(b,hidden,obs,branch))

    def test_costs(self):
        sample = {("q",DAY):"landed",("p",DAY):"available",("r",DAY):"cancelled"}
        stats = statistics(sample)
        tables,traffic = deploy(stats["counts"])
        self.assertEqual(traffic["date"],[14])
        self.assertEqual(traffic["cells"],[12,12])
        self.assertEqual(stats["labels"]["conditional"],2)
        self.assertEqual(probabilities(DAY,tables["date"]),(F(1,3),)*3)
        body = packet("date",1,stats["counts"])
        for wrong in (body+b"0",body[:-1],b"\0"+body[1:]):
            with self.assertRaises(ValueError):
                parse("date",1,wrong)

    def test_known(self):
        seen = []
        tools = NS(get_reservation_details=lambda k:NS(
                   user_id="u",reservation_id="k",created_at="2024-05-01",status=None,cabin="economy",
                   insurance="no",flights=[NS(flight_number="a",date="2024-05-16"),NS(flight_number="b",date=DAY)]))
        def read(*p):
            seen.append(p)
            return "landed"
        tools.get_flight_status = read
        tabs,_ = deploy(statistics({})["counts"])
        forecast(tools,"u","k",tabs,"none")
        self.assertEqual(seen,[])
        output,n = forecast(tools,"u","k",tabs,"one")
        self.assertEqual((n,seen),(1,[("b",DAY)]))
        self.assertEqual(set(output.values()),{(1,0,0)})

    def test_ties(self):
        self.assertEqual(classify((F(1,3),)*3),"refer")
        self.assertEqual(classify((0,F(1,2),F(1,2))),"decline")
        for j,k in enumerate(LABELS):
            self.assertEqual(loss((F(1,3),)*3,k),F(2,3))
            self.assertEqual(loss((1,0,0),k),2*int(j>0))
