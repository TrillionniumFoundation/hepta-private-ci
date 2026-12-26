from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace as NS
from . import band_live as live
from .band import N,FIRST,admit,size


class Conditional(TestCase):
    def test_menu(self):
        candidate=next(iter(admit(116)-admit(FIRST)))
        for k in ("band","narrow"):
            self.assertFalse(live.eligible(k,None,116))
            self.assertTrue(live.eligible(k,(14,0,4),15))
            self.assertFalse(live.eligible(k,(*candidate,5),FIRST))
        self.assertTrue(live.eligible("band",(*candidate,5),116))
        self.assertRaises(ValueError,live.eligible,"guess",None,1)

    def test_feedback_controls_late_choices(self):
        # Feed deliberate wrong actions with the same blinded observations.
        for wrong in (237,238,274):
            slot=next(iter(admit(116)-admit(84)))
            seq=[(14,0,4)]*(N+1)+[(*slot,4)]+[(14,0,4)]*(live.B-N)
            tick=[]
            def use(ctx,actor,law,pub,info,env,group,flip):
                tick.append(pub)
                if pub==0:
                    return None
                return (0,int(flip),pub>wrong)
            exchange=iter([True,False])
            with (patch.object(live,"frozen",return_value=(NS(w=None),None,(1,2,3,4),None)),
                  patch.object(live,"key",return_value="00"),
                  patch.object(live,"stream",return_value=iter(range(len(seq)))),
                  patch.object(live,"discrete",side_effect=seq.__getitem__),
                  patch.object(live,"use",side_effect=use)):
                a=live.profile(None,None,"normal",1,lambda _:next(exchange),"01"*32,"band")
            self.assertEqual(a["n"],live.B)
            self.assertEqual(a["split"],dict(errors=wrong,selected=size(wrong),
                                             arrivals=N+1,attempts=N+1))
            self.assertEqual(N+1 in tick,wrong==237)
            self.assertEqual(a["meter"]["failed"],1)
