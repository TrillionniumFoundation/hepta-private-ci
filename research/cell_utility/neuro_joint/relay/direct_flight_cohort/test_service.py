from unittest import TestCase
from ..direct_flight_ipc.test_ipc import put,blank
from ..direct_flight_join.verify import intervals,compare
from .workers import launch


class Cohort(TestCase):
    def pair(self,work,width,phase):
        before,_ = launch(work,"joint",False,False,width,phase)
        after,_ = launch(work,"joint",True,True,width,phase)
        self.assertEqual(len({r["record"] for r in before+after}),1)
        self.assertEqual(before[0]["journal"],after[0]["journal"])
        self.assertEqual(len(after[0]["journal"]),132)
        intervals(before,False)
        intervals(after,True)
        return after[0]["journal"],compare(before,after,"joint")

    def test_ties_and_withdrawal(self):
        work = blank()
        work[1].proposals[1] = {0:12}
        work[2].proposals[1] = {0:12}
        work[1].enabled = False
        put(work,7,3,0)
        journal,report = self.pair(work,16,0)
        self.assertEqual(journal[0],[1,255,224,56,280])
        self.assertEqual(report["sales"],1)
        work[2].enabled = False
        self.assertEqual(self.pair(work,16,4)[1]["sales"],0)

    def test_burst(self):
        work = blank()
        for i in range(8):
            work[i].proposals[1] = {i:65535}
        for w,remaining in ((16,112),(32,0)):
            journal,_ = self.pair(work,w,0)
            self.assertEqual(journal[0][-1],remaining)
            self.assertEqual(journal[1][1],30 if w == 16 else 0)

    def test_width_and_last(self):
        work = blank()
        work[1].proposals[143] = {11:65536}
        put(work,575,7,11)
        self.assertEqual(self.pair(work,16,0)[1]["sales"],0)
        self.assertEqual(self.pair(work,32,4)[1]["sales"],1)
        work[1].proposals[143] = {11:65535}
        self.assertEqual(self.pair(work,16,0)[1]["sales"],1)
