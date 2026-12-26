from fractions import Fraction as F
from datetime import datetime,timedelta
from itertools import product
from unittest import TestCase
from .observed import rates,route,variants,plan,chronology


ZERO = datetime(2026,1,1)
PRIOR = (F(2,3),F(1,2),F(1,3))


def panel():
    seqs = []
    for i in range(3):
        seqs.append([dict(start_time=(ZERO+timedelta(hours=t)).isoformat(),
                          end_time=(ZERO+timedelta(hours=t+1)).isoformat(),reward_info={"reward":1})
                     for t in range(4)])
    return seqs


class Clock(TestCase):
    def test_deadline(self):
        history = ([(ZERO-timedelta(seconds=1),0),(ZERO,1),(ZERO+timedelta(seconds=1),1)],[],[])
        p,n = rates(history,ZERO)
        self.assertEqual(n,(2,0,0))
        self.assertEqual(p,(F(1,2),)*3)
        rows = panel()
        for i in range(3):
            del rows[i][3]["reward_info"]
        first,info = plan(rows,PRIOR,history)
        self.assertEqual(sum(first["fixed"]["known"]),3)
        self.assertFalse(info["inverted"])

    def test_late_changes_nothing(self):
        rows = panel()
        rows[1][1]["end_time"] = (ZERO+timedelta(hours=5)).isoformat()
        a = plan(rows,PRIOR,([],[],[]))
        del rows[1][1]["reward_info"]
        b = plan(rows,PRIOR,([],[],[]))
        self.assertEqual(a,b)
        self.assertEqual(a[0]["fixed"]["known"],(True,False,True))

    def test_bounds(self):
        for statuses in product((None,0,1),repeat=3):
            possible,drops = variants(PRIOR,statuses)
            self.assertEqual(len(drops),3-statuses.count(None))
            for choices in product((0,1),repeat=3):
                real = tuple(c if z is None else z for c,z in zip(choices,statuses,strict=True))
                self.assertIn(route(PRIOR,real),possible)

    def test_inversion(self):
        rows = panel()
        rows[0][3]["start_time"] = (ZERO-timedelta(hours=1)).isoformat()
        proposals,info = plan(rows,PRIOR,([(ZERO,1)],[],[]))
        self.assertTrue(info["starts_out_of_order"] and info["inverted"])
        self.assertEqual((info["initial"][0],info["early"][0]),(1,0))
        self.assertEqual(proposals["early"]["known"],(False,)*3)
        self.assertEqual(chronology({1:rows})["ordered"],12)
