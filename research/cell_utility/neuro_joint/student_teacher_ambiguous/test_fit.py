from itertools import product
from unittest import TestCase
from . import fit as f


class Relaxation(TestCase):
    def test_all_choices(self):
        g=f.G
        a=f.a
        rates={a.Gate(i):[i*g//4]*2 for i in (0,1,2,3,4)}
        menus=[{gate:[(gate.mode*3+j%3)*g]*2 for gate in rates} for j in range(4)]
        basis=[g//10]*4
        info=dict(gates=rates,actions=menus,fees=[[g]*2]*4)
        for top in (2,3,4):
            bounds,front=f.relax(info,top,basis)
            for i,record in enumerate(bounds["certificates"],1):
                estimate=max(sum(menus[j][p][1] for j,p in enumerate(rule))-g
                    for rule in product(rates,repeat=i) if max(p.mode for p in rule)<=top
                    and sum(rates[p][0]*basis[j] for j,p in enumerate(rule))<=g*g//20)
                self.assertGreaterEqual(record["upper"],estimate)
                rule=f.propose(info,basis,front,i,record["price"])
                self.assertEqual(len(rule),i)
                self.assertTrue(all(z.mode<=top for z in rule))
