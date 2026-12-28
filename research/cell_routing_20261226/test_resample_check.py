from unittest import TestCase

from resample_check import records,validate,verify


class Public(TestCase):
    def test_frozen(self):
        self.assertEqual(verify(),1)

    def test_repeated_pool(self):
        d=records("d")
        d["rows"]["5"][2]["support"]=d["rows"]["5"][3]["support"]
        self.assertRaises(ValueError,validate,d,"d")

    def test_missing_draw(self):
        d=records("c")
        d["rows"]["5"].pop()
        self.assertRaises(ValueError,validate,d,"c")

    def test_wrong_denominator(self):
        d=records("c")
        d["summary"]["5"]["tail"]="1/120"
        self.assertRaises(ValueError,validate,d,"c")

    def test_wrong_baseline(self):
        d=records("c")
        d["arms"][1]="fixed"
        self.assertRaises(ValueError,validate,d,"c")

    def test_promoted(self):
        d=records("d")
        d["summary"]["10"]["passes"]=True
        self.assertRaises(ValueError,validate,d,"d")
