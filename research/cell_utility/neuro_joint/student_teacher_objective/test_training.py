import json
from types import SimpleNamespace
from unittest import TestCase

from . import train as t

a,g = t.a,t.g


def profile():
    yield dict(role="assistant",tool_calls=[])
    yield dict(role="user",content="please check my orders")
    yield dict(role="assistant",tool_calls=[dict(name="get_user_details",id="fixture",
                                               arguments=dict(user_id="owner"))])
    yield dict(role="tool",id="fixture",error=False,content=json.dumps(dict(user_id="owner",orders=["a","b"])))
    raise AssertionError("read future teacher")


class Checks(TestCase):
    def test_no_peeking(self):
        db = SimpleNamespace(users={"owner":SimpleNamespace(orders=["a","b"])})
        cut,why = g.cut(profile(),"owner",db)
        self.assertEqual((cut.end,why),(4,"ok"))
        self.assertEqual(g.cut(profile(),"other",db),(None,"wrong_profile"))
        self.assertEqual(g.cut([dict(role="assistant",tool_calls=[dict(name="get_order_details")])],
                               "owner",db),(None,"prior_action"))

    def test_budget_and_member(self):
        sample = g.host.Visible(False,True,False,1,1,0)
        obs = a.State("cancel",(False,)*4,(sample,))
        w = (0,)*len(a.features(obs,(0,)))
        stop = (0,)*len(a.stopping(obs,3,((0,),0,0)))
        models = {k:dict(set=w,stop=stop) for k in a.TAGS}
        models["member"] = ((0,)*26,(0,)*40)
        for key in a.CANDIDATES:
            for budget in a.BUDGETS:
                used = []
                def take(j):
                    self.assertEqual(j,len(used))
                    used.append(j)
                    self.assertLess(j,budget)
                    return sample
                selected = a.run(key,obs.text,obs.mentions,budget,take,models)
                self.assertTrue(set(selected)<=set(used))
                if key==a.MAIN:
                    self.assertEqual(used,[0])

    def test_tags(self):
        for text in ("cancel several", "return", "change refund both","nothing"):
            self.assertEqual(a.policy.flags(text),a.policy.flags(g.tags(text)))
