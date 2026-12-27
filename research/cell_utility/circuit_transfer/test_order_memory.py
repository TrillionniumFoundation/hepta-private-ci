from fractions import Fraction
import json
import os
from pathlib import Path
import unittest
import order_memory as m

R = json.loads(Path(__file__).with_name("order_memory.json").read_bytes())
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


class Memory(unittest.TestCase):
    def test_tie(self):
        labels = [({"a","b","c","d"},("x","y")),({"a"},("a","z")),({"a"},("x","y"))]
        y,ids,a,b = m.retrieve({"a","b"},labels)
        self.assertEqual(Fraction(a,b),Fraction(1,2))
        self.assertEqual(ids,(0,1,2))
        self.assertEqual(y,("x","y"))
        self.assertEqual(m.retrieve(set(),labels), ((),(),0,1))
        self.assertEqual(m.retrieve({"u"},labels), ((),(),0,1))

    def test_same_batch(self):
        def sample(t,k,y):
            return m.u.Record(t,k,0,0,frozenset(["a","b"]),tuple(y),(0,0))
        bank = [sample(0,"train","ab")]
        demo = [sample(0,"z","cd"),sample(0,"j","cd"),sample(1,"z","cd")]
        q = m.score(bank,demo)
        self.assertEqual(m.score(bank,demo[::-1]),q)
        self.assertEqual(q["new"]["2/3"][2],0)
        self.assertEqual(q["repeat"]["2/3"][2:6],[1,1,0,1])

    def test_table(self):
        self.assertEqual(m.summary(R["folds"]),R["summary"])
        self.assertEqual(R["summary"]["total"]["2/3"],[756,96,510,277,233,155,123,45,18,269,27,11])
        self.assertEqual(R["summary"]["new"]["2/3"][6:9],[10,0,1])
        self.assertFalse(R["live"])

    @unittest.skipUnless(all(ARGS),"public simulations")
    def test_raw(self):
        self.assertEqual(m.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
