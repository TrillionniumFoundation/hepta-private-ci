from unittest import TestCase
from .bridge import receiver,prepare,operate
from .leaf import Selector,Leaf


def block(size,last):
    return [(h%5,t,t,last) for t in range(3) for h in range(size)]


class Control(TestCase):
    def test_denied(self):
        self.assertIsNone(Selector([843],"short",1).observe(bytes([1])))
        self.assertIsNone(Selector([5035],"short",1,consent=True).observe(bytes([1])))
        with self.assertRaises(ArithmeticError):
            Leaf(5035,consent=True)

    def test_saturation(self):
        gate=Selector([4935,4801],"count",117,consent=True)
        for _ in range(1180):
            gate.cold_query()
        self.assertEqual(gate.progress,118)
        gate.observe(b"\x01")
        self.assertEqual(gate.choice,4935)
        with self.assertRaises(ArithmeticError):
            gate.observe(b"\x01")

    def test_future_hidden(self):
        # The final block has opposite answers and no opportunity to pay for them later.
        with receiver() as child:
            for prefix,expected in (([block(30,1)],5035),([block(12,0),block(18,1)],843)):
                traces=[operate(child,prepare(prefix+[block(10,y)]),"mms","candidate") for y in (0,1)]
                self.assertEqual(traces[0],traces[1])
                code,actions,usage,digest=traces[0]
                self.assertEqual(code,expected)
                self.assertEqual(actions[:90],bytes(90))
                self.assertEqual(usage[7],1+len(prefix))
                self.assertEqual(usage[2],60 if expected==5035 else 0)
                self.assertEqual(usage[8],2)
                self.assertEqual(usage[9],240)
                self.assertEqual(usage[10],120)
                self.assertEqual(len(digest),64)
