from unittest import TestCase


from ..direct_stream.test_stream import synthetic
from .replay import FIELDS,panel
from .schedule import EXTRA,REGIMES,RULES,SWITCH,Profile,decision,next_root,shuffle


def fake_old():
    return [dict(ledger=[dict(take=True) for j in range(4)]) for i in range(8)]


def data():
    waves = synthetic()
    return [waves[1],waves[3],waves[1],waves[3]]


class Roles(TestCase):
    def test_price(self):
        rates = [0,1,5,5,4,3,8,6]
        self.assertEqual(next_root("price",6,1<<6,rates,rates,()),7)
        visited = (1<<6)|(1<<7)
        self.assertEqual(next_root("price",7,visited,rates,rates,()),2)
        self.assertEqual(next_root("near",7,visited,rates,rates,()),0)
        self.assertEqual(next_root("costly",7,visited,rates,rates,()),0)
        self.assertEqual(next_root("far",7,visited,rates,rates,()),2)

    def test_roles(self):
        for start in range(8):
            for rule in RULES:
                current,used = start,0
                perm = shuffle(start,rule)
                for j in range(7):
                    used |= 1<<current
                    current = next_root(rule,current,used,[0]*8,[0]*8,perm)
                count = (used|1<<current).bit_count()
                self.assertEqual(count,1 if rule=="fixed" else 8)

    def test_limits(self):
        self.assertEqual(EXTRA,63)
        self.assertEqual(SWITCH.size,9)
        profiles = [Profile(2000+i,3000+i,111,0) for i in range(8)]
        for root in range(8):
            for reg in REGIMES:
                needed = 1007 if reg=="common" else 1000
                for notice in (True,False):
                    boundary = needed if notice else needed-EXTRA
                    a = decision(boundary,boundary,root,profiles,reg,notice)
                    b = decision(boundary-1,boundary-1,root,profiles,reg,notice)
                    self.assertTrue(a["take"])
                    self.assertFalse(b["take"])
                    self.assertEqual(a["virtual"],0)
                    self.assertGreaterEqual(b["balance"],b["virtual"])
        low = [Profile(168,3000,315,7)]*8
        self.assertEqual(decision(0,0,1,low,"common",True)["draw"],147)

    def test_policy(self):
        result,_ = panel(data(),None,fake_old())
        for name in RULES:
            for i,r in enumerate(result["common"][name]):
                v = [dict(zip(FIELDS,x,strict=True)) for x in r["ledger"]]
                self.assertEqual(v[0]["root"],i)
                self.assertTrue(all(x["take"] for x in v))
                self.assertEqual(r["roots"],1 if name=="fixed" else 4)
                self.assertEqual(r["active"],7 if name=="fixed" else 22)
                if name=="fixed":
                    self.assertEqual(r["all"],result["natural"]["incremental"][i]["all"])

    def test_no_future(self):
        current = data()
        changed = list(current)
        changed[2] = [(x,1-y,ids) for x,y,ids in current[2]]
        a,_ = panel(current,None,fake_old())
        b,_ = panel(changed,None,fake_old())
        for reg in REGIMES:
            for name in RULES:
                for x,y in zip(a[reg][name],b[reg][name],strict=True):
                    self.assertEqual(x["ledger"][:2],y["ledger"][:2])
                    self.assertEqual(x["ledger"][2][0],y["ledger"][2][0])
