from dataclasses import replace
import unittest
from .parts import extract,assess,score,F


def example(db=True,content="alpha 1,000",facts=("Alpha","1000"),user="first",seed=1):
    task = dict(user_scenario={"x":1},evaluation_criteria=dict(communicate_info=facts))
    checks = [dict(info=f,met=f.lower() in content.lower().replace(",","")) for f in facts]
    met = all(x["met"] for x in checks)
    reward = dict(db_check=dict(db_match=db,db_reward=int(db)),reward_basis=["DB","COMMUNICATE"],
        communicate_checks=checks,reward_breakdown=dict(DB=int(db),COMMUNICATE=int(met)),reward=int(db and met))
    e = dict(reward_info=reward,seed=seed,messages=[dict(role="user",content=user),
                                                  dict(role="assistant",content=content)])
    return extract(task,e)[0]


class Test(unittest.TestCase):
    def test_whole(self):
        x,y = example(content=""),example(db=False)
        status,result = assess([x,y])
        self.assertTrue(all(status.values()))
        self.assertFalse(result["single"])
        self.assertTrue(result["whole_gain"])
        self.assertFalse(result["fact_gain"])

    def test_partial(self):
        x = example(content="alpha",user="help",seed=0)
        y = example(content="1,000")
        status,result = assess([x,y])
        self.assertFalse(status["seed"] or status["opening"] or status["full"])
        self.assertTrue(result["fact_gain"])
        self.assertFalse(result["whole_gain"])
        self.assertFalse(assess([replace(x,db=False),replace(y,db=False)])[1]["pooled"])

    def test_scope(self):
        x,y = example(),example(facts=())
        self.assertTrue(x.success and y.success)
        self.assertIsNone(assess([x,y])[1])
        self.assertIsNone(assess([replace(x,reasons=("reward",)),x])[1])
        self.assertFalse(assess([example(user=""),example(user="")])[0]["full"])

    def test_weights(self):
        x,y,z = example(content=""),example(db=False),example()
        groups = [(0,[x,y]),(0,[x,x]),(1,[z,z])]
        result = score(groups,[0,1,2])
        self.assertEqual(result["weights"]["extra"]["mean"],F(1,4))
        self.assertEqual(result["aligned"]["charged_trajectories"],6)
        self.assertEqual(result["covered"],2)
