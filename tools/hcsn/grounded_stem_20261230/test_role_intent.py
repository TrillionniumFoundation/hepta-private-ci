import unittest
import numpy as np
from . import role_intent as r,role_intent_eval as e,intent_cell as c


class Role(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names,cls.events,cls.t=r.construct()
        cls.reader=r.Reader(cls.events)

    def test_legacy(self):
        slow=c.Matcher(self.events)
        for v in self.events:
            text=v.replace("&"," again ").replace("*","s")
            self.assertEqual(slow.active(text),self.reader.active(text))
        self.assertEqual(slow.active("xyz whisky"),self.reader.active("xyz whisky"))

    def test_edit(self):
        self.assertEqual(len(self.events),1017)
        before,after=self.t["original"],self.t["joint"]
        self.assertEqual(int(np.count_nonzero(before!=after)),495)
        self.assertTrue(np.array_equal(self.t["extra"]+self.t["coefficients"]-before,after))
        self.assertLessEqual(abs(after).max(),12)

    def test_shared_cues(self):
        rows=self.reader.active("I need to raise my credit limit")
        sub=self.reader.separate(rows,self.t["joint"])
        self.assertLess(len(sub),len(rows))
        self.assertIn(self.events.index("limit&raise"),sub)
        self.assertIn(self.events.index("credit limit"),sub)
        self.assertNotIn(self.events.index("limit"),sub)

    def test_negative(self):
        queries=["change pin","my pin is blocked","my card payment was declined","cash withdrawal declined"]
        pred,_=e.predict(queries,self.events,self.t,self.t["original"],self.t["joint"])
        winners=pred["joint"].tolist()
        self.assertEqual(winners[0],self.names.index("pin_change"))
        self.assertNotEqual(winners[1],winners[0])
        self.assertEqual(winners[2],self.names.index("card_declined"))
        self.assertNotEqual(winners[3],winners[2])

    def test_outside(self):
        old=np.array([self.names.index("exchange_rate"),self.names.index("gas"),-1])
        joint=np.array([self.names.index("exchange_rate"),self.names.index("gas"),self.names.index("pin_change")])
        m=e.measure(self.names,["exchange_rate","oos","oos"],dict(joint=joint,original=old),True)
        self.assertEqual(m["counts"]["joint"]["outside_false"],1)
        self.assertEqual(m["counts"]["joint"]["all_open_outside_false"],2)
        self.assertEqual(m["paired"]["outside_loss"],1)
        self.assertFalse(m["gates"]["no_more_false"])


if __name__=="__main__":
    unittest.main()
