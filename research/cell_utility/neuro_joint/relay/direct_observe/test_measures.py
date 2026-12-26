from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .measure import Loss,score
from .run import study


def transcript(task,trial,domain="airline",unknown=False):
    a,b = ("get_flight_status","book_reservation") if domain=="airline" else ("calculate","get_order_details")
    calls = [dict(name=a,id="known",requestor="assistant")]
    if unknown:
        calls.append(dict(name=b,id="other",requestor="assistant"))
    return dict(task_id=task,trial=trial,reward_info=dict(reward=int(trial!=0)),messages=[
        dict(role="user"),dict(role="assistant",tool_calls=calls),
        *[dict(role="tool",id=c["id"],requestor="assistant") for c in reversed(calls)],
        dict(role="assistant"),dict(role="user"),dict(role="assistant")])


class MeasureTests(TestCase):
    def test_coverage(self):
        s = Loss()
        for _ in range(3):
            s.add("a",1,1)
        s.add("b",0,None)
        result = s.result()
        self.assertEqual(result["coverage"],.5)
        self.assertEqual(result["conditional"],0.)
        self.assertEqual(result["control"],1.)
        self.assertEqual(result["charged"],.5)
        self.assertEqual(result["always_reply"],.5)
        self.assertIsNone(Loss().result()["coverage"])

    def test_nonleading(self):
        episodes = [("a",transcript(1,t,unknown=True)) for t in range(4)]
        full = [(None,{0:4,5:0})]*4
        partial = [(1,{0:4})]*4
        result = score(episodes,full,partial,{"get_flight_status"})
        self.assertEqual(result["counts"]["first_refusal_nonleading"],4)
        self.assertEqual(result["counts"]["prior_at_refusal"],4)
        self.assertEqual(result["loss"]["limited"]["charged"],1.)
        self.assertEqual(result["loss"]["provisional"]["charged"],.5)
        self.assertEqual(result["loss"]["full"]["charged"],0.)
        self.assertFalse(result["pass_panel"])
        with self.assertRaises(ValueError):
            score(episodes,full,full,{"get_flight_status"})

    def test_profiles_immutable(self):
        def data(archive,domain,teacher):
            from prefix import task_root
            tasks = sorted((task_root(domain,k),k) for k in range(12))
            eps = [transcript(k,t,domain,unknown=(i>=8 and t==2))
                   for i,(_,k) in enumerate(tasks) for t in range(4)]
            return [k for k,_ in tasks],eps
        for d in ("airline","retail"):
            with patch(study.__module__+".read",data), TemporaryDirectory() as work:
                result,_ = study(Path(work),None,d,0)
            self.assertEqual(result["manifest"]["subset"],1)
            self.assertEqual(result["training"]["learned"],24)
            self.assertEqual(result["training"]["failed"],8)
            for panel in result["panels"].values():
                self.assertTrue(panel["equal"])
                self.assertEqual(panel["counts"]["rejected"],4)
                self.assertEqual(panel["profiles"]["full"]["observed"],16)
                self.assertEqual(panel["profiles"]["limited"]["observed"],12)
