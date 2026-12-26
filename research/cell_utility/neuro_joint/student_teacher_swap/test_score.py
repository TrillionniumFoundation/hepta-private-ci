from unittest import TestCase

from . import score as s


class TestScore(TestCase):
    def test_matched(self):
        row=s.paired([4,1,3],2,{"source":None,"target":2},[("a",2),("b",3),("a",2)])
        self.assertIsNone(row["source"]["matched"])
        self.assertEqual(row["source"]["hits"],2)
        self.assertEqual(row["target"]["hits"],3)
        self.assertEqual(row["target"]["matched"]["mean"],"7/2")
        self.assertEqual(row["uniform"]["mean"],"8/3")
        self.assertEqual(row["uniform"]["losses"],1)
