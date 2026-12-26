from itertools import product
from unittest import TestCase
from .wire import Confirmation,recover,schedule,resolve


class TestLocal(TestCase):
    def test_infer(self):
        # For each slot, no quote, only remote, only local, tie, lower
        # remote or higher remote. Include both local offer paths.
        options = ((None,None),(None,2),(3,None),(3,3),(3,1),(3,5))
        for pairs in product(options,repeat=4):
            final = {k:min(v for v in p if v is not None) for k,p in enumerate(pairs) if p!=(None,None)}
            posted = {k:v for k,(v,w) in enumerate(pairs) if v is not None}
            required = {k:v for k,v in final.items() if k not in posted or posted[k]>v}
            full = {k:v for k,v in posted.items() if k%2}
            replies = {k:v for k,v in posted.items() if not k%2}
            self.assertEqual(recover(full,replies,required),final)
        with self.assertRaises(ValueError):
            recover({1:2},{1:2},{})
        with self.assertRaises(ValueError):
            recover({1:2},{},{1:2})
        # A provisional, undeliverable bid outside the current window
        # would create a spurious active slot. The protocol forbids it.
        self.assertNotEqual(recover({7:123},{},{}),{})

    def test_response(self):
        table = {k:k%8 for k in range(32)}
        self.assertIsNone(schedule(1,{},table,"next"))
        for n in range(1,33):
            final = {k:k+5 for k in range(n)}
            for kind in ("next","now","late","stale","missing","wrong"):
                raw = schedule(143,final,table,kind)
                target,receipt = resolve(143,final,raw,kind=="late")
                if kind in ("stale","late","missing"):
                    self.assertEqual((target,receipt),({},b"\xff"))
                else:
                    self.assertEqual(target,{k:(table[k]+int(kind=="wrong"))%8 for k in final})
                    self.assertEqual(receipt,bytes([143]))
                    with self.assertRaises(ValueError):
                        resolve(143,final,raw+b"\x00",False)
        with self.assertRaises(ValueError):
            resolve(144,{1:1},None,False)

    def test_receipt(self):
        for delayed in (False,True):
            c = Confirmation(delayed)
            c.open(142)
            with self.assertRaises(ValueError):
                c.accept(142+int(not delayed),bytes([142]))
            c.accept(142+int(delayed),bytes([142]))
            with self.assertRaises(ValueError):
                c.open(142)
            c.open(143)
            with self.assertRaises(ValueError):
                c.accept(143+int(delayed),bytes([142]))
            self.assertEqual([c.issued,c.delivered,c.confirmed],[2,1,1])
            with self.assertRaises(ValueError):
                c.end()
            c.accept(143+int(delayed),b"\xff")
            self.assertEqual(c.terminal,int(delayed))
            with self.assertRaises(ValueError):
                c.accept(143+int(delayed),b"\xff")
            c.end()

    def test_daily_boundary(self):
        from types import SimpleNamespace
        from .transit import Simulation,directory
        service = Simulation({}, "gate",False)
        for t in range(1,14):
            start = (t-1)%12*32
            seen = [set(range(start+4*i,start+4*i+4)) for i in range(8)]
            due = set(range(start+32,start+64)) if t%12 else set()
            service.plan(t,seen,due)
            service.remote = directory({k:k%8 for k in due})
            books = [SimpleNamespace(full={}) for _ in range(8)]
            if t in (1,2,11):
                books[3].full = {start+32:505}
            service.step(t,[],books,None,[0]*8,[0]*8,False)
        link = service.links[1,"next"]
        link.status.end()
        self.assertEqual((link.confirm,link.status.terminal,link.consecutive),(3,1,1))
        self.assertEqual(service.local.public,{})
