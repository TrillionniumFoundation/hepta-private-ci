from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Metrics(TestCase):
    def test_simulated_selection(self):
        local = {str(count):"00"*48 for count in e.d.PREFIXES}
        bills = {str(count):[[0,0,0,0]]*48 for count in e.d.PREFIXES}
        panels = {label:"01"*48 for label in e.tr.permutations()}
        locked = dict(local=local,bills=bills,choices={"fixed_group":{"16":panels}})
        table = {0:dict(net=F(0),unclear=F(0)),1:dict(net=F(1),unclear=F(1))}
        tables = dict.fromkeys(e.d.CONDITIONS,table)
        ref = dict.fromkeys(e.d.CONDITIONS,dict(fixed=1,known="1",unclear=1))
        fees = dict.fromkeys(((i,128) for i in e.tr.SLOTS),0)
        record = e.sheet(locked,tables,ref,fees,"fixed_group",16,"random")["layers"]["all"]
        self.assertEqual(record["assignments"],768)
        self.assertEqual(record["counts"]["vs_solo"]["better"],768)
        self.assertEqual(record["mean"]["vs_fixed_2048"],"0")
        self.assertEqual(record["mean"]["vs_solo_2048"],str(4096-128))
        self.assertEqual(e.ledger(locked,"fixed_group",16)["total"],6144)
