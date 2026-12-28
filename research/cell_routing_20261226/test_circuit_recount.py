from unittest import TestCase

import numpy as np

from circuit_recount import enumerate_cuts,unique_top
from reserve_check import events


class Recount(TestCase):
    def test_no_other_choice_on_tie(self):
        ok,second=unique_top(np.array([[1.,-.2,1.],[.7,.4,-1.],[.8,.9,.7]]))
        self.assertEqual(second.tolist(),[1.,.4,.8])
        self.assertEqual(ok.tolist(),[[False]*3,[True,False,False],[False,True,False]])

    def test_ineligible_winner_not_replaced(self):
        a=np.array([0,1,0,0])
        y=np.array([0,1,-1,-2])
        rows=events(y,a,a)
        old=np.array([True,False,False,False])
        ok=np.array([False,True,True,False])
        score=np.array([.98,.5,.5,.6])
        self.assertEqual(enumerate_cuts(rows,old,ok,score),(None,0))
        score[2]=.49
        self.assertEqual(enumerate_cuts(rows,old,ok,score),(.5,0))
        ok[0]=True
        self.assertEqual(enumerate_cuts(rows,old,ok,score),(.5,1))
