from unittest import TestCase
from .receipt import Root,Permission,pack,unpack,ordinal,PRICE


class Receipt(TestCase):
    def test_all_bytes(self):
        for mode,period,k in (("permit",64,4),("amount",18,14)):
            for position in range(period):
                accepted = 0
                for code in range(256):
                    try:
                        unpack(mode,position,bytes([code]))
                        accepted += 1
                    except ValueError:
                        pass
                self.assertEqual(accepted,k)
                states = [(x,b*11,0) for x in (0,1) for b in (0,1)] if mode=="permit" else [
                    (0,0,0),*((1,g,g) for g in range(0,37,3))]
                seen = set()
                for z,c,g in states:
                    raw = pack(mode,position,z,g,c)
                    seen.add(raw)
                    expected = z,(c>=PRICE if mode=="permit" else g)
                    self.assertEqual(unpack(mode,position,raw),expected)
                    for d in range(1,period):
                        with self.assertRaises(ValueError):
                            unpack(mode,position+d,raw)
                    self.assertEqual(unpack(mode,position+period,raw),expected)
                self.assertEqual(len(seen),k)

    def test_ledger(self):
        for budget in range(80):
            for flag,g in [(0,0),*((1,k) for k in range(0,37,3))]:
                root,peer = Root(budget),Permission(budget>=PRICE)
                yes = budget>=PRICE
                for end in (root,peer):
                    self.assertEqual(end.choose(143,6,2,"double",True),(True,yes))
                if yes:
                    raw = root.answer("permit",144,flag,g)
                    for t,broken in ((144,b""),(143,raw)):
                        with self.assertRaises(ValueError):
                            peer.accept(t,broken)
                    with self.assertRaises(ValueError):
                        peer.reset()
                    peer.accept(144,raw)
                    with self.assertRaises(ValueError):
                        peer.accept(144,raw)
                self.assertEqual(root.authorized(),peer.authorized())
                root.reset()
                peer.reset()
                self.assertEqual(root.choose(1,6,2,"double",True),peer.choose(1,6,2,"double",True))

    def test_unannounced_deposit(self):
        root,peer = Root(10),Permission(False)
        root.balance += 1
        self.assertNotEqual(root.choose(1,6,2,"double",True),peer.choose(1,6,2,"double",True))
        self.assertNotEqual(11>=PRICE,11>=12)

    def test_boundary(self):
        self.assertEqual([ordinal(0,t) for t in range(1,144) if t%12],list(range(132)))
        self.assertEqual(ordinal(1,1),132)
        with self.assertRaises(ValueError):
            ordinal(0,12)
        for mode in ("amount","permit"):
            with self.assertRaises(ValueError):
                pack(mode,0,1,38,40)
        self.assertEqual(pack("permit",0,1,12,12),pack("permit",0,1,36,36))
