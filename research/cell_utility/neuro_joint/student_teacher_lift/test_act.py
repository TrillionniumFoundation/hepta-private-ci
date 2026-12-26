from unittest import TestCase
from . import act as a


class Routing(TestCase):
    def test_budget(self):
        heads={"retail":(0,)*85}
        for cap in (1,2,3):
            hits=[]
            def read(j):
                hits.append(j)
                return a.g.host.Visible(j==0,False,False,0,0,0)
            for arm,n in [("retail",cap),("gate_retail",1),("first",1),("mentioned",1),("skip",0)]:
                hits.clear()
                response=a.predict(arm,heads,"",(True,False,False),cap,read)
                self.assertEqual(hits,list(range(n)))
                self.assertTrue(set(response)<=set(hits))

    def test_missing(self):
        self.assertEqual(a.execute(None,None,None,False,None,"air_2",3),a.Outcome((),(),0,0))
