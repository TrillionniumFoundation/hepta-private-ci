from unittest import TestCase
from .bridge import prepare
from .holdout import trace,commit,select,plans,support,fit,application
from .holdout_score import assess


class Cut(TestCase):
    def setUp(self):
        self.base=[[(0,t,t+3*i,int(i==0)) for t in range(3) for _ in range(25)] for i in range(4)]
        self.heads=plans("mms12")["7"]
        self.frame=trace(range(4),prepare(self.base),self.heads,"mms12")

    def test_exclusion(self):
        self.assertEqual(select(self.frame,2,"strict"),self.frame[:2])
        self.assertEqual(select(self.frame,2,"replace"),self.frame[:1]+self.frame[2:3])
        self.assertEqual(select(self.frame,0,"strict"),[])
        self.assertEqual(select(self.frame,3,"repeat"),self.frame)
        for g in range(4):
            other=list(self.base)
            other[g]=[(a,b,c,1-y) for a,b,c,y in other[g]]
            row=trace(range(4),prepare(other),self.heads,"mms12")
            self.assertEqual(row[:g+1],self.frame[:g+1])
            self.assertEqual(support([self.frame],g,"strict",self.base),
                             support([row],g,"strict",other))

    def test_seen(self):
        a=self.frame[1]
        self.assertTrue(a.prefix)
        seen,cost=support([self.frame],2,"seen",None)
        self.assertFalse(cost["supervised_rows"])
        self.assertEqual(application(a,"Z+past",*fit(seen,"Z+past")),(True,True))
        strict,_=support([self.frame],2,"strict",self.base)
        self.assertEqual(application(a,"Z+past",*fit(strict,"Z+past")),(False,True))

    def test_end_to_end(self):
        data=[self.frame,self.frame]
        saved=commit(data,self.heads,"mms12",self.base)
        table=assess("mms12",self.base,data,self.heads,saved)
        self.assertLess(table["all"]["gross"],0)
        self.assertEqual(table["silent"]["gross"],0)
        self.assertTrue(table["all"]["harmed"])
