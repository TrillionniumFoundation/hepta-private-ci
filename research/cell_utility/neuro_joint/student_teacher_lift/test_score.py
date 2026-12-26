from unittest import TestCase
from . import score as s


class Sign(TestCase):
    def test_exact(self):
        for selected,truth,field in [((0,),{0},"exact"),((0,),{1},"omitted"),((0,1),{0},"surplus"),
                                     ((0,),{2},"uncovered")]:
            raw=s.metrics(s.a.Outcome(selected,(0,1),1,2),truth,2,False,False)
            row=s.summary(raw)
            self.assertEqual(row[field],1)
            self.assertEqual(s.Q(row["net"]),(1 if field=="exact" else 0)-s.Q(3,50))

    def test_all_signs(self):
        self.assertEqual(s.paired([1]*6)["extreme"],2)
        self.assertEqual(s.paired([1,-1]*3)["extreme"],64)
        self.assertEqual(s.paired([0]*6)["ties"],6)
