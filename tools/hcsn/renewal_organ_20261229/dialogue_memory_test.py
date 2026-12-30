"""Offline temporal controls. Synthetic projected class labels only."""
import unittest
import dialogue_memory as dm


def observation(narrow,home,signal=False,first=False,text="",veto=None):
    return first,text,bytes([narrow,narrow,narrow,int(signal),home,home,home if veto is None else veto,
                             int(signal),0,home])


class Controls(unittest.TestCase):
    def setUp(self):
        self.engine=dm.h.CarryAssembly()

    def stream(self,events):
        return list(dm.run(self.engine,events))

    def test_first(self):
        self.assertRaises(ValueError,self.stream,[observation(1,1)])
        values=[observation(i%7,i,first=True) for i in (2,40,63)]
        self.assertTrue(all(x==(i%7,i)*7 for i,x in zip((2,40,63),self.stream(values))))

    def test_request(self):
        a,b,c=self.stream([observation(6,63,first=True),observation(1,0,text="yes"),
                           observation(3,52,text="Now find me a concert")])
        self.assertEqual(b[-2:],(6,63))
        self.assertEqual(c[-2:],(3,52))
        self.assertEqual(c[6:8],(6,63))
        self.assertEqual(a[-2:],c[4:6])

    def test_signal(self):
        a,b=self.stream([observation(0,54,first=True),observation(4,0,True,veto=2)])
        self.assertEqual(b[-2:],(4,54))

    def test_separation(self):
        values=self.stream([observation(6,63,first=True)]+[observation(0,0)]*25)
        self.assertTrue(any(x[-4:-2]!=x[-2:] for x in values))
        self.assertTrue(all(x[-2:] in ((0,0),(6,63)) for x in values))
        self.assertEqual(values[-1][-2:],(0,0))

    def test_requests_are_offline(self):
        self.assertFalse(dm.request("the same train"))
        self.assertTrue(dm.request("I need a train"))
        self.assertFalse(dm.request("I need that train"))


if __name__=="__main__":
    unittest.main()
