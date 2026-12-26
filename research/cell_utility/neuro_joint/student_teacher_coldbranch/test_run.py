from unittest import TestCase

from . import run as m
from ..student_teacher_coldmeta.test_probe import blocks

p,w=m.p,m.w


class Check(TestCase):
    def test_codec(self):
        self.assertEqual(len({p.order(k) for k in p.ALL}),72)
        for choice in p.ALL:
            self.assertEqual(p.decode(p.encode(choice)),choice)
            self.assertEqual(m.b.profile(p.order(choice)),m.b.profile(p.IDS))
        for k in (72,255):
            with self.assertRaises(ArithmeticError):
                p.decode(bytes([k]))

    def test_quotes(self):
        rows=[(100,200,300)]*6
        self.assertEqual(m.c.choose(rows),p.ZERO)
        rows[2]=(101,200,301)
        with self.assertRaises(ArithmeticError):
            m.c.choose(rows)

    def test_pay(self):
        bill=m.pay([3000]*6,p.ZERO,0,100)
        self.assertIsNone(bill["required"][6]["first_positive_extra"])
        self.assertEqual(bill["required"][6]["zero"],-6*(m.POLL+100))
        bill=m.pay([3000]*6,p.ROUNDS[-1],6*m.POLL+600,100)
        self.assertEqual(bill["required"][6]["first_positive_extra"],2)

    def test_nodes(self):
        inputs=blocks()
        workers={i:w.Owner(i,raw) for i,raw in inputs.items()}
        ledger,choice,out,logs,cpu=m.c.run(inputs)
        self.assertEqual(out,out[:3]*8)
        live=m.validate(workers,ledger,choice,logs)
        result=m.enumerate_all(workers,ledger,choice,live)
        self.assertLessEqual(result["lowest"],result["single"])
        logs[0].pop()
        with self.assertRaises(ArithmeticError):
            m.validate(workers,ledger,choice,logs)
