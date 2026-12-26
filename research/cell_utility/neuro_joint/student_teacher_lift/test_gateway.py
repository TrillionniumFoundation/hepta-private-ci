from unittest import TestCase
from types import SimpleNamespace as Row
from . import gateway as g


class Prefix(TestCase):
    def test_prior(self):
        row=[{"role":"user","content":"tickets"},
             {"role":"assistant","tool_calls":[{"name":"get_reservation_details"}]},
             {"role":"user","content":"later cancel"}]
        prefix,reason=g.cut(row,"synthetic")
        self.assertEqual((prefix.index,prefix.text,prefix.profile,reason),(1,"tickets",False,"ok"))

    def test_conflict(self):
        bad={"name":"get_user_details","arguments":{"user_id":"someone"}}
        self.assertEqual(g.cut([{"role":"assistant","tool_calls":[bad]}],"other"),(None,"wrong_account"))

    def test_permit(self):
        class Sample:
            def get_user_details(self,k):
                return self.db.users[k]
            def get_reservation_details(self,k):
                return self.db.reservations[k]
        row=Row(user_id="synthetic",reservation_id="ABC123",origin="SFO",destination="LGA",
                cabin="economy",flights=[Row(flight_number="HAT000",date="2026-01-22")])
        db=Row(users={"synthetic":Row(user_id="synthetic",reservations=["ABC123"])},
               reservations={"ABC123":row})
        text="SFO to LGA in economy 2026-01-22 ABC123"
        for masked in (False,True):
            s=g.Session(Sample,db,{},"synthetic",text,masked)
            self.assertEqual(s.mentions,(not masked,))
            self.assertEqual(s.take(0),g.host.Visible(not masked,False,False,2,1,2))
            self.assertEqual(s.finish((0,)),((0,),(0,)))
            with self.assertRaises((ValueError,ArithmeticError,AssertionError)):
                s.take(0)
