from unittest import TestCase
from ..direct_cancel_sync.test_sync import sample
from .tree import Network,Diagnostic,MODES,FORMS,CELLS,subtree


class Test(TestCase):
    def test_every_cut(self):
        for form in FORMS:
            for fmt in MODES:
                for cut in CELLS[1:]:
                    link = Network(form,1,f"off{cut}",fmt)
                    audit = Diagnostic(link)
                    own = [sample(1<<i) for i in CELLS]
                    link.apply(1,own)
                    audit.check(1,[[sample(0)]*8,own])
                    affected = len(subtree(cut,form))
                    slots = 56 if fmt=="strict" else affected*(8-affected)
                    self.assertEqual(audit.ledger["late_slots"],slots)
                    if fmt=="partial":
                        self.assertEqual(link.finish()["wire"],602)
                    if cut==7 and fmt=="strict":
                        self.assertEqual(link.finish()["wire"],196 if form=="tree" else 280)

    def test_retain_and_recover(self):
        for form in FORMS:
            for mode in MODES:
                link = Network(form,1,"ok",mode)
                audit = Diagnostic(link)
                history = [[sample(0)]*8]
                for e,fault in enumerate(("ok","off1","off1","ok"),1):
                    link.fault = fault
                    own = [sample(e*(1<<i)) for i in CELLS]
                    history.append(own)
                    link.apply(e,own)
                    audit.check(e,history)
                    self.assertEqual(audit.origins[0][1],e if fault=="ok" else 1)
                    if mode=="partial":
                        self.assertEqual(audit.origins[1][0],e)
                self.assertEqual(link.remote[0],sample(4*254))

    def test_return_direction(self):
        tree = Network("tree",1,"off1","partial")
        tree.apply(1,[sample(1)]*8)
        self.assertEqual(tree.remote[1],sample(7))
        self.assertEqual(tree.remote[0],sample(3))
        self.assertEqual(tree.remote[7],sample(7))
        self.assertEqual(tree.remote[6],sample(3))

    def test_idle(self):
        tree = Network("star",8,"ok","partial")
        self.assertEqual(tree.finish(),{"load":[0]*8})
        tree.apply(1,[sample(0)]*8)
        self.assertEqual(tree.finish()["wire"],644)
        self.assertEqual(tree.finish()["load"][0],644)
