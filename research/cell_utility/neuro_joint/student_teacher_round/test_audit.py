from fractions import Fraction as Q
from unittest import TestCase
from . import audit as a


class Full(TestCase):
    def test_totals(self):
        rows=a.a.populations({name:[1]*8 for name in a.a.NAMES})
        labels={k:(ok,1000 if ok else 0) for k,(ok,_) in rows.items()}
        self.assertEqual(a.vertices(labels,75)[1],Q(750,a.M))
        self.assertEqual(a.vertices(labels,95)[1],Q(1000,a.M))
        inverted={k:(ok,0 if ok else 1000) for k,(ok,_) in rows.items()}
        self.assertEqual(a.vertices(inverted,75)[1],Q(1000,a.M))
        self.assertEqual(a.vertices(inverted,95)[1],Q(50,a.M))

    def test_increment(self):
        price=[a.money(i) for i in (1649,1650)]
        self.assertEqual(Q(price[1]["wire"])-Q(price[0]["wire"]),Q(290,48))
