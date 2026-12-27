from unittest import TestCase
from .channel import Link,Model,transmit,EVENTS,FORMATS,TOPOLOGY,CELLS,summarize
from ..direct_cancel_sync.test_sync import sample


class Test(TestCase):
    def test_gap(self):
        own = [sample(int(i==7)) for i in CELLS]
        for t in TOPOLOGY:
            for fmt in FORMATS:
                link = Link(t,1,"once",fmt)
                for j in range(1,8):
                    link.finish(j,own)
                    target = 0 if fmt=="delta" or j==1 else 1
                    self.assertEqual(link.models[0].visible,sample(target))
                self.assertEqual(link.bill["timeouts"],1 if t=="ring" else 3)

    def test_reordering(self):
        for fmt in FORMATS:
            link = Link("ring",1,"reorder",fmt)
            for j in range(1,8):
                link.finish(j,[sample(j)]*8)
                seen = ((j//2)*2 if fmt=="snapshot" else j-1)
                if fmt=="delta" and j%2==0:
                    seen = j-1
                self.assertEqual(link.models[0].visible,sample(seen))
            self.assertEqual(link.summary()["pending"],8)
            self.assertEqual(link.bill["stale"],24 if fmt=="snapshot" else 0)

    def test_modes(self):
        for t in TOPOLOGY:
            for e in EVENTS:
                for m in FORMATS:
                    link = Link(t,2,e,m)
                    for i in range(1,13):
                        link.finish(i,[sample(i*k) for k in CELLS])
                    bill = link.summary()
                    self.assertEqual(bill["wire"],sum(bill[k] for k in ("requests","responses","receipts")))
                    keys = ("applied","unavailable","lost_after_receipt","stale","pending")
                    self.assertEqual(sum(bill.get(k,0) for k in keys),48)
                    if e=="outage":
                        self.assertEqual(bill["wire"],(326 if t=="ring" else 196)*6)

    def test_duplicate(self):
        for m in FORMATS:
            model = Model(m)
            self.assertTrue(model.apply(1,sample(1)))
            self.assertFalse(model.apply(1,sample(1)))
            self.assertEqual(model.visible,sample(1))
