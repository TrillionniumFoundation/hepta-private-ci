from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from itertools import permutations,product
from unittest import TestCase
from ..direct_flight_socket.protocol import ACK,HEADER
from ..direct_flight_obscured.tree import alternatives
from .opening import trial,fields,BASE,MODES
from .prefix import expected,cutoff,value,risk,RESOLUTION


def all_orders(code,paid,law):
    # Unequal gross favors and a double without any follow-up.
    sums = [0]*5
    mass = 0
    for jobs in permutations(((0,0),(21,0),(24,12),(30,15))):
        for tape in product((0,1),repeat=6):
            state = cursor = net = 0
            mass += 1
            for t,(x,y) in enumerate(jobs,1):
                if x:
                    gate = tape[cursor]
                    cursor += 2
                    net += gate*x-11
                    if y and gate:
                        buy = code>>state&1
                        result = int(law[t-1] or tape[cursor-1]) if buy else 0
                        net += y*result-11*buy
                        state = state*(4 if paid else 3)+1+buy+result
                    elif paid:
                        state = 4*state+4
                sums[t] += net
    return tuple(F(a,mass) for a in sums)


class Prefix(TestCase):
    def test_enumeration(self):
        for paid in (False,True):
            for code in (0,1,13,51):
                prefix = expected((4,3,2,27,75),paid,[code],[F(1)])
                for law,row in zip(alternatives(4),prefix,strict=True):
                    self.assertEqual(row,all_orders(code,paid,law))

    def test_discount(self):
        row = (F(0),F(-2),F(3),F(5),F(7))
        sunk = 55
        for u in (F(0),F(1,10),F(1,2),F(1)):
            q = 1-u
            check_value = q**4*row[-1]+sum(u*q**i*(v-sunk) for i,v in enumerate(row[:-1]))
            self.assertEqual(value(row,sunk,u),check_value)
        self.assertEqual(cutoff(row[:2],sunk),(0,0))
        begin,end = cutoff(row,sunk)
        self.assertEqual(end-begin,F(1,RESOLUTION))
        self.assertLessEqual(value(row,sunk,end),0)
        self.assertGreater(value(row,sunk,begin),0)
        self.assertEqual(risk([row,row],sunk)["shared"],F(7,62))

    def test_one(self):
        for d in (0,1,7,13):
            row = (F(0),F(d))
            a,b = cutoff(row,55)
            self.assertTrue(a<=F(d,d+55)<=b)


class Public(TestCase):
    def test_all(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            for kind in BASE+MODES:
                for d in ((1,) if kind in BASE else (1,3,128)):
                    for k in {0,d-1}:
                        for balance in (0,10,11,30):
                            tx,choice,clock,reads = trial(pool,123,kind,d,k,balance)
                            increment = fields(kind,d)
                            self.assertEqual(tx,[HEADER.size+increment,1,ACK.size+increment,1])
                            self.assertEqual(choice,(k,int(kind!="plain" and balance>=11)))
                            self.assertEqual(len(clock),7)
                            self.assertTrue(min(reads)>=1)

    def test_stop(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            for issue in ("different","missing"):
                wire,choice,_,_ = trial(pool,123,"public",5,4,30,issue)
                self.assertIsNone(choice)
                self.assertEqual(wire,[HEADER.size,1,0,0])
