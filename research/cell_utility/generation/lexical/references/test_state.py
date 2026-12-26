"""No archive required. Local synthetic identities have no external meaning."""
import copy
import json
import unittest

import numpy as np

from ..parallel.schema import Schema
from ..telecom.corpus import Episode
from . import state,fit,score

PHONE,DETAIL = state.PHONE,state.DETAIL
S = Schema((PHONE,DETAIL),(PHONE,DETAIL))


def action(m=None,**kwargs):
    return dict(role="assistant",tool_calls=[dict(name=m,arguments=kwargs)] if m else [])


def reply(**values):
    return dict(role="tool",requestor="assistant",content=json.dumps(values))


def transcript(prefix,match=True,first=0):
    a,b = prefix+"a",prefix+"b"
    return [action(),dict(role="user",content="test input"),action(PHONE,phone_number="5550100"),
            reply(customer_id=prefix+"c",line_ids=[a,b],bill_ids=[prefix+"f"],phone_number="5550100"),
            action(DETAIL,id=(a,b)[first]),reply(line_id=(a,b)[first],device_id=prefix+"d",
                    plan_id=prefix+"p",phone_number="5550100" if match else "5550134"),
            action(DETAIL,id=prefix+"p"),reply(plan_id=prefix+"p"),action()]


def panel(messages):
    return state.Panel([Episode(i//4,i%4,0,v,0) for i,v in enumerate(messages)],{PHONE:1,DETAIL:2},S)


class ReferenceState(unittest.TestCase):
    def test_rename(self):
        first = panel([transcript("local")])
        second = panel([transcript("renamed")])
        for key in first.x:
            np.testing.assert_array_equal(first.x[key],second.x[key])
        np.testing.assert_array_equal(first.pointer,second.pointer)
        self.assertEqual(first.pointer.tolist(),[16,0,14,16])
        self.assertEqual(first.default.tolist()[:3],[16,0,1])

    def test_no_future(self):
        a = transcript("one")
        b = copy.deepcopy(a)
        b[4:] = [action("other"),dict(role="user",content="another"),action()]
        x,y = panel([a]),panel([b])
        self.assertNotEqual(x.y[1],y.y[1])
        np.testing.assert_array_equal(x.x["full"][:2],y.x["full"][:2])
        np.testing.assert_array_equal(x.possible[:2],y.possible[:2])
        c = panel([transcript("one",first=1)])
        self.assertNotEqual(x.pointer[1],c.pointer[1])
        np.testing.assert_array_equal(x.x["full"][1],c.x["full"][1])
        self.assertFalse(np.array_equal(x.x["full"][2],c.x["full"][2]))

    def test_shape_length_and_reference_are_separate(self):
        a,b = transcript("one"),transcript("one",match=False)
        c = copy.deepcopy(a)
        c[3] = reply(line_ids=["onea"],bill_ids=["onef"],customer_id="onec",phone_number="5550100")
        original,changed,shorter = (panel([m]) for m in (a,b,c))
        np.testing.assert_array_equal(original.x["shape"],shorter.x["shape"])
        self.assertFalse(np.array_equal(original.x["length"],shorter.x["length"]))
        np.testing.assert_array_equal(original.x["length"],changed.x["length"])
        self.assertFalse(np.array_equal(original.x["full"],changed.x["full"]))
        self.assertEqual(original.same[2],2)
        self.assertEqual(changed.same[2],1)

    def test_target_unavailable(self):
        a = transcript("one")
        a[4] = action(DETAIL,id="not-present")
        p = panel([a])
        self.assertEqual(p.pointer[1],state.MISSING)
        method,both,ref = fit.hits(p,(p.y,p.pointer))
        self.assertTrue(method.all())
        self.assertFalse(both[1] or ref[1])
        self.assertFalse(p.possible[0].any())

    def test_reset_and_prioritized_aliases(self):
        a = transcript("one")
        b = transcript("two")
        b[3] = reply(line_ids=["twoa","twoa"],customer_id="twoa")
        x = panel([a,b])
        self.assertFalse(x.possible[4].any())
        self.assertEqual(x.pointer[5],0)
        self.assertEqual(np.flatnonzero(x.possible[5]).tolist(),[0])

    def test_hierarchical_bound(self):
        series = [transcript("one"),transcript("two",match=False),
                  transcript("three"),transcript("four",match=False)]
        series[1][-1] = action(PHONE)
        # With conflicting labels under the same refined state there is no strict gain.
        before = score.ceilings(panel(series))
        self.assertEqual(before["length"]["task_accuracy"],before["full"]["task_accuracy"])
        series[3][-1] = action(PHONE)
        sample = panel(series)
        upper = score.ceilings(sample)
        self.assertLess(upper["length"]["task_accuracy"],upper["full"]["task_accuracy"])
        self.assertEqual(upper["full"]["task_accuracy"],1.)
        y = sample.y.copy()
        y[-1] = 0
        metrics,rates = score.metrics(sample,(y,sample.pointer))
        self.assertEqual(metrics["trials"],3)
        self.assertEqual(rates["trials"][0],.75)

    def test_groups(self):
        rates = {s:{k:{n:np.full(38,float(k=="full")) for n in
                       ("trials","actions","with_details")} for k in ("length","full","history")}
                 for s in score.PRIMARY}
        tests,passed = score.comparisons(rates)
        self.assertTrue(passed)
        self.assertEqual(len(tests),12)
        self.assertTrue(all(t["wins"]==38 for t in tests))


if __name__=="__main__":
    unittest.main()
