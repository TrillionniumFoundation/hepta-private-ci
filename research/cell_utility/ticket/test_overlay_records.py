from unittest import TestCase
from .overlay_table import HERE, report, rows


class CheckTable(TestCase):
    def test_report(self):
        self.assertIn(report(),(HERE/"OVERLAY.md").read_text())
        for row in rows():
            self.assertEqual(sum(row[2:6]),586)
            self.assertEqual(sum(row[6:10]),row[5])

    def test_labels(self):
        subset = [r for r in rows() if r[1]=="both_scaled"]
        self.assertEqual([(r[2],r[4]) for r in subset],[(410,65),(409,60),(404,65)])
        self.assertEqual([r[11] for r in subset],[12,9,10])
        self.assertEqual([r[14] for r in subset],[0,0,0])

    def test_global_upper(self):
        base = {"41":1075,"83":1127,"127":1144}
        self.assertEqual([(r[0],r[1],r[12]-base[r[0]]) for r in rows()
                          if r[12]>base[r[0]]],[("41","latent_scaled",1)])
        self.assertTrue(all(r[-1]<=base[r[0]] for r in rows()))
