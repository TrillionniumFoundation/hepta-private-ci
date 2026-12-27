from unittest import TestCase
from prefix import ACTIONS
from . import tracking as s,policy as p


class History(TestCase):
    def test_temporal_order(self):
        observed = []
        tracker = s.Tracker("airline",lambda state:observed.append(state))
        index = ACTIONS["airline"].index
        tracker.take(dict(kind="reply"),False)
        tracker.take(dict(kind="user",mask=0),False)
        tracker.take(dict(kind="calls",first=index("get_user_details"),count=2),False)
        tracker.take(dict(kind="result",slot=1),False)
        self.assertFalse(observed)
        tracker.take(dict(kind="result",slot=0),True)
        self.assertEqual(observed[0].history,9*48+5*8+4)
        self.assertFalse(tracker.actions)
        tracker.take(dict(kind="calls",first=index("get_reservation_details"),count=1),False)
        tracker.take(dict(kind="result",slot=0),True)
        self.assertEqual(observed[1].history,13*48+1*8)
        self.assertTrue(observed[1].roles.startswith(observed[0].roles))
        tracker.take(dict(kind="calls",first=index("transfer_to_human_agents"),count=1),False)
        self.assertEqual([e.truth for e in tracker.actions],[1,3])

    def test_positions(self):
        for window in p.WINDOWS:
            for size in range(1,50):
                for n in range(1,size+1):
                    indexes = [p.position(window,i,n,size) for i in range(n)]
                    self.assertEqual(indexes,sorted(set(indexes)))
                    self.assertTrue(0<=indexes[0]<=indexes[-1]<size)

    def test_skipped_ordinal(self):
        records = {i:[list(range(5))]*3 for i in range(12)}
        slots = [(j,i,0,None) for j in (0,2) for i in range(12)]
        self.assertEqual(p.select(records,slots,"front")[-1],(2,)*3)
        self.assertEqual(p.select(records,slots,"tail")[0],(3,)*3)
        self.assertEqual(p.select(records,slots,"middle")[-1],(3,)*3)

    def test_no_support(self):
        old = s.State(3,187,b"y",b"o")
        blank = s.State(4,223,b"n",b"j")
        model = p.head([s.Label(old,1,None)]*24)
        cards = p.forecast(blank,model)
        self.assertFalse(any(z[2] for z in cards))
        self.assertEqual(cards[0],cards[2])
