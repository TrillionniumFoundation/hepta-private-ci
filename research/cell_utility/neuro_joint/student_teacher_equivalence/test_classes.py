from unittest import TestCase,mock

from ..student_teacher_withdraw.test_cell import enroll,play
from . import classes as q


class Equivalence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common,cls.stats = q.universal()

    def setUp(self):
        self.device,self.ticket = enroll()
        play(self.device,self.ticket)
        packets = self.device.seal(self.ticket)
        self.states = tuple(sorted(k for k,_ in packets[0].states if "." in k))
        self.assertEqual([q.coarse(k) for k in self.states],["1001","1101"])

    def forecast(self,a,b):
        return tuple((k,(q.RULES.index(name),)*4) for k,name in zip(self.states,(a,b),strict=True))

    def test_short_bound(self):
        self.assertEqual(self.stats["views"],15601)
        self.assertEqual(self.stats["states"],9)
        self.assertEqual(self.stats["largest_minimum_size"],3)
        partial = {}
        for i in range(4):
            for obs in q.witnesses(i):
                code,choices = q.batch.options(obs)
                partial[code] = q.refine(partial.get(code,(0,)*q.N),choices)
        self.assertEqual(partial,self.common)

    def test_refusal(self):
        with self.assertRaises(ValueError):
            q.send(self.device,self.ticket,self.common)
        self.device.revoke(self.ticket)
        with self.assertRaises(PermissionError):
            q.send(self.device,self.ticket,self.common,approved=True)
        with self.assertRaises(PermissionError):
            q.refresh(self.device,self.ticket,((),{},self.ticket),(),self.common)

    def test_public_and_optional(self):
        raw = q.send(self.device,self.ticket,self.common,approved=True)
        table = q.receive(raw,self.ticket,self.states,self.common)
        self.assertEqual(table,q.private(self.device,self.ticket,approved=True))
        a = self.forecast("first","first_unread")
        b = self.forecast("first_unread","first_unread")
        c = self.forecast("first_unread","unread")
        d = self.forecast("first_unread","roster")
        self.assertNotEqual(a,b)
        self.assertNotEqual(q.index(b,self.common),q.index(c,self.common))
        self.assertTrue(q.observed_equal(self.device,a,c))
        self.assertFalse(q.observed_equal(self.device,c,d))
        old = a,self.device.answer(self.ticket,a),self.ticket
        with mock.patch.object(self.device,"answer",side_effect=RuntimeError("offline")):
            self.assertTrue(q.refresh(self.device,self.ticket,old,b,self.common)[1])
            with self.assertRaises(RuntimeError):
                q.refresh(self.device,self.ticket,old,c,self.common)
            self.assertTrue(q.refresh(self.device,self.ticket,old,c,self.common,table)[1])
            with self.assertRaises(RuntimeError):
                q.refresh(self.device,self.ticket,old,d,self.common,table)

    def test_bad_metadata(self):
        for entry in ([1,[]],[0,[[0,"77"]]],[0,[[3,"10"]]],[0,[[0,"11"],[0,"11"]]]):
            with self.assertRaises(ValueError):
                q.receive(q.encoded(entry),self.ticket,self.states,self.common)
