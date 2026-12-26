import json
from hashlib import sha256
from unittest import TestCase

import numpy as np

from . import replay as r
from .test_session import FRAMES


class Report(TestCase):
    def test_only_structural_fields(self):
        class Restricted(dict):
            def __getitem__(self,k):
                if k not in ("role","name","id","tool_calls"):
                    raise AssertionError("unauthorized field")
                return super().__getitem__(k)

            def get(self,k,default=None):
                if k not in ("role","name","id","tool_calls"):
                    raise AssertionError("unauthorized field")
                return super().get(k,default)

        items = [Restricted(name="get_order_details",id=k) for k in ("first","second")]
        messages = [Restricted(role="user"),Restricted(role="assistant",tool_calls=items),
                    Restricted(role="tool",id="second"),Restricted(role="tool",id="first"),
                    Restricted(role="assistant")]
        p = r.Projection()
        for j,m in enumerate(messages):
            p.take(j,m)
        self.assertEqual([v.result for v in p.frames],[None,None,1,0,None])
        self.assertFalse(p.pending)
        events = [dict(seq=0,kind="user",cues=[]),dict(seq=1,kind="assistant",
                  action="get_order_details",parallel=True),dict(seq=2,kind="tool"),
                  dict(seq=3,kind="tool"),dict(seq=4,kind="assistant",action="reply",parallel=False),
                  dict(seq=5,kind="end",success=True)]
        expected = r.stream_owner.accumulate("retail",events)[1]
        np.testing.assert_array_equal(r.cold(p.frames),expected)
        np.testing.assert_array_equal(r.cold([r.s.Structure.of(f) for f in FRAMES]),expected)

    def test_totals(self):
        data = json.loads((r.HERE/"results.json").read_bytes())
        self.assertEqual(data["files"],{k:sha256((r.HERE/k).read_bytes()).hexdigest() for k in r.FILES})
        fit,test = (data[k]["structure"] for k in ("train","evaluation"))
        self.assertEqual(data["fit_revoked"]+fit["shadow_revoked"]+test["shadow_revoked"],data["approvals"])
        self.assertEqual((fit["learned"],fit["failed"],fit["duplicates"],data["tombstones"]),(299,73,372,372))
        self.assertEqual(fit["callbacks"],fit["duplicate_callbacks"])
        self.assertEqual((test["observed"],test["callbacks"],test["scorable"]),(396,11125,5024))
        self.assertTrue(data["restored"] and data["heldout_immutable"] and data["position_model_unchanged"])
        self.assertEqual(data["active"],0)
        self.assertEqual(sum(data["rows"]),4420-299)
        for group in fit,test:
            self.assertEqual(group["scored_suggestions"]+group.get("abstained",0),group["scorable"])
            self.assertLess(group["matched"],group["scored_suggestions"])
