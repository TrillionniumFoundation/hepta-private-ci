import random
from unittest import TestCase

from prefix import encoded
from ..student_teacher_withdraw.test_cell import enroll,play
from . import delta as d

s = d.m.s


def synthetic(n):
    for j in range(n):
        obs = s.View(3,references=(1,) if j>=2 else (),scope="known")
        yield s.Frame(2*j,"user",obs)
        yield s.Frame(2*j+1,"assistant",observed=s.Outcome())


class LocalChecks(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common = d.q.universal()[0]

    def setUp(self):
        device,ticket = enroll()
        self.device,self.ticket = device,ticket
        play(device,ticket,frames=lambda:synthetic(3))
        play(device,ticket,1,frames=lambda:synthetic(17))
        packet, = device.seal(ticket)
        keys = sorted(k for k,_ in packet.states if "." in k)
        self.assertEqual(len(keys),3)
        self.older = tuple((k,(6 if k.startswith("1011") else 0,0,0,0)) for k in keys)
        self.new = tuple((k,(6,0,0,0) if ".begin." in k else v) for k,v in self.older)
        self.base = self.older,device.answer(ticket,self.older),ticket
        self.truth = device.answer(ticket,self.new)

    def cache(self,mode="sync",approved=True):
        return d.Cache(self.device,self.ticket,self.base,self.common,mode,approved=approved)

    def test_propagation(self):
        self.assertNotEqual(self.truth,self.base[1])
        for mode in d.MODES:
            local = self.cache(mode)
            h = local.header(7)
            request = d.message(h,local.baseline,self.new)
            raw,counts = local.run(request,7)
            actual = d.apply(self.base[1],raw,h)
            if mode=="stale":
                self.assertNotEqual(actual,self.truth)
                self.assertEqual(counts["replayed"],2)
            else:
                self.assertEqual(actual,self.truth)
                self.assertGreaterEqual(counts["indirect"],2)
            self.assertEqual(local.reply,self.base[1])

    def test_many_edits(self):
        rng = random.Random(7791)
        for mode in set(d.MODES)-{"stale"}:
            local = self.cache(mode)
            for branch in range(8):
                changes = tuple((k,tuple(rng.randrange(10) for _ in range(4))) for k,_ in self.older)
                target = d.q.index(changes,self.common)
                h = local.header(branch)
                result,_ = local.run(d.message(h,local.baseline,target),branch)
                self.assertEqual(d.apply(self.base[1],result,h),self.device.answer(self.ticket,changes))

    def test_stale_and_wrong_scope(self):
        with self.assertRaises(ValueError):
            self.cache(approved=False)
        local = self.cache()
        h = local.header(1)
        raw = d.message(h,local.baseline,self.new)
        for other,branch in ((self.cache(),1),(local,2)):
            with self.assertRaises(ValueError):
                other.run(raw,branch)
        self.device.revoke(self.ticket)
        with self.assertRaises(PermissionError):
            local.run(raw,1)
        local.close()
        self.assertFalse(local.baseline or local.index or local.reply or local.checkpoints)

    def test_malformed(self):
        local = self.cache()
        h = local.header(2)
        good = d.message(h,local.baseline,self.new)
        for data in (b"",good+b" ",encoded([h,[]]),encoded([h,[[0,"6666"],[0,"6666"]]]),
                     encoded([h,[[3,"6666"]]]),encoded([h,[[0,"7777"]]])):
            with self.assertRaises(ValueError):
                local.run(data,2)
        for diff in ([["0,less,0,0,0",None]],[["other",[]]],[["0,less,1,1,-1",["1","1","1","1"]]]):
            with self.assertRaises(ValueError):
                d.apply(self.base[1],encoded([h,diff]),h)
