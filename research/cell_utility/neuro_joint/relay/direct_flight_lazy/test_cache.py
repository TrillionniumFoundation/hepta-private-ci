from unittest import TestCase
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_windowcode.codec import frame
from .cache import Cache,Profile,send,read


class Demand(TestCase):
    def test_replacement(self):
        for name in ("cold","tuple","index"):
            state = Profile(name)
            initial = frozenset(range(32))
            other = frozenset(range(3,35))
            one = state.get(1,initial)
            self.assertEqual(one is state.get(1,initial),name!="cold")
            with self.assertRaises(ValueError):
                state.get(1,other)
            two = state.get(2,other)
            self.assertEqual(one.index[3],3)
            self.assertEqual(two.index[3],0)
            self.assertIsNot(one,two)
            with self.assertRaises(ValueError):
                state.get(1,initial)
            with self.assertRaises(ValueError):
                state.get(12,other)

    def test_mixed(self):
        due = frozenset(range(32))
        part = (0,0,3,300,35,100)
        for n in range(33):
            for pieces,reply,up in (((),{},True),((part,),{},False),((part,),{34:204},True)):
                full = {k:65535 if k%3 else 100 for k in range(n)}
                expected = frame(1,EDGES,up,pieces,reply,full,1,due)
                for method in ("cold","tuple","index"):
                    source,recipient = Cache(method),Cache(method)
                    wire = send(1,EDGES,up,pieces,reply,full,1,due,source)
                    self.assertEqual(wire,expected)
                    result = read(1,EDGES,up,wire,due,recipient)
                    self.assertEqual(result,(pieces,reply,full,1))
                    self.assertEqual((source.t,recipient.t),(int(n>0),)*2)
                    with self.assertRaises(ValueError):
                        read(1,EDGES,up,wire[:-1],due,recipient)
