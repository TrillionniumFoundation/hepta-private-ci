from fractions import Fraction as F
import json
import unittest

from . import control as c,train

PENDING=((3,1),(5,2),(6,2),(4,2))
SHIPPED=((3,1),(4,2),(4,2),(7,2))
CLOSED=((3,1),(4,2),(4,2),(4,2))


class Dialogue(unittest.TestCase):
    def test_exact_expected_value(self):
        for rows in (PENDING,SHIPPED,CLOSED):
            for ch in c.CHANNELS:
                opts=c.menu(rows,ch)
                self.assertGreaterEqual(opts["two"].value,opts["fixed"].value)
                self.assertGreaterEqual(opts["two"].value,opts["one"].value)
                self.assertGreaterEqual(opts["one"].value,opts["zero"].value)
                for name,tree in opts.items():
                    actual=F(0)
                    for j,(y,n) in enumerate(rows):
                        outcomes=list(c.paths(tree,lambda mask:c.reply(ch,j,mask),True))
                        self.assertEqual(sum(p for p,*_ in outcomes),1)
                        for p,a,d,refusal in outcomes:
                            if refusal:
                                self.assertEqual(a,-1)
                            actual+=p*n*(c.utility(a,y)-c.ASK*d)
                    if name!="transfer" or ch=="clean":
                        self.assertEqual(actual/7,tree.value)

    def test_bounds(self):
        for rows,cost in ((PENDING,2),(SHIPPED,F(10,7)),(CLOSED,1)):
            self.assertEqual(c.limits(rows)["mean"],str(cost))
            self.assertEqual(c.fit(rows,"clean",2).value,1-c.ASK*cost)

    def test_access(self):
        opts={"s":c.menu(PENDING,"clean")}
        silent=c.choose("two",(0,)*4,"s",5,opts)
        self.assertEqual(silent,opts["s"]["zero"])
        self.assertEqual(c.choose("two",(0,1,0,0),"s",5,opts,True).action,5)
        active=c.choose("two",(0,1,1,0),"s",5,opts,True)
        self.assertNotEqual(active.mask,0)
        with self.assertRaises(ArithmeticError):
            list(c.paths(active,lambda mask:self.fail()))
        with self.assertRaises(ArithmeticError):
            list(c.paths(active,lambda mask:(F(0),F(1),F(1)),True))
        self.assertEqual(list(c.paths(active,lambda mask:(F(0),F(0),F(1)),True)),
                         [(F(1),-1,1,True)])

    def test_record(self):
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(lock["sources"],train.inventory())
        self.assertEqual(lock["feedback"],1078)
        for k,v in lock["trees"].items():
            for status,group in v.items():
                self.assertEqual(set(group),set(c.MODES))
                self.assertEqual(group["transfer"],lock["trees"]["clean"][status]["two"])
