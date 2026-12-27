from fractions import Fraction as F
import unittest
from ..direct_poll_edge.bridge import feed
from ..direct_tick_fold.codec import pack
from .slot import capacity,code,deterministic,price


class Verify(unittest.TestCase):
    def test_prices(self):
        e = [(0,0),(131,800),(379,1500)]
        l = [(0,0),(143,800),(379,1500)]
        self.assertEqual(capacity(e,l,5),F(12,5))
        self.assertEqual(capacity(e,e,5),0)
        self.assertIsNone(capacity(e,[(0,0)],5))
        rows = price(e,l,5,(0,450))
        self.assertEqual(rows["live1"]["positive"],[[F(700,243),F(100,17)]])
        self.assertEqual(rows["live1"]["values"][-1],7)
        for k in ("live7","start1","start7"):
            self.assertFalse(rows[k]["positive"])

    def test_fields(self):
        for n in range(4):
            for a in range(37 if n else 1):
                c = code("both",(n,a,a))
                self.assertEqual(len(c),1)
                self.assertEqual(divmod(c[0],64),(n,a))
                self.assertEqual(c,code("both",(n,a,0)))
        self.assertEqual(code("both",(0,0,0)),bytes([0]))
        msg = feed((bytes([0]),),[(("assign",0,2),[(0,0,0,0)],None)],[1])
        self.assertEqual(msg[0][2],bytes([0]))

    def test_counterfactual(self):
        def tape(bit):
            return [(("assign",0,2),[(0,0,0,0)],b""),
                    (("poll",1,2),[(0,0,0,1)],pack(1,[(0,bit)],True)),
                    (("assign",1,2),[(0,3,1,1)],None)]
        self.assertEqual(deterministic([[(1,tape(0)),(1,tape(0))]],2)["terminal"],1)
        with self.assertRaisesRegex(ValueError,"ambiguous prefix"):
            deterministic([[(1,tape(0)),(1,tape(1))]],2)


if __name__=="__main__":
    unittest.main()
