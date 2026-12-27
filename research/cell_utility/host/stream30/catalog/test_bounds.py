"""Fictitious confirmations and exhaustive finite-cache checks. No account, archive or SDK."""
from collections import Counter
from itertools import product
import json
from unittest import TestCase
from unittest.mock import patch

from . import bounds
from .spans import array, fields, match


def pair(method, args=None, ok=True):
    return [dict(role="assistant", tool_calls=[dict(name=method, id="synthetic", arguments=args)]),
            dict(role="tool", id="synthetic", error=not ok, content="ignored")]


def opening():
    return pair("find_user_id_by_email", {"unused": "ignored"})


def seen(n):
    return pair("get_product_details", {"product_id": f"{n:010}"})


def process(messages):
    blob = json.dumps(messages).encode()
    counts = Counter()
    bounds.project(blob, (0, len(blob)), counts)
    return counts


class Bounds(TestCase):
    def test_authority(self):
        self.assertRaises(ValueError, bounds.run, None, approved=False)
        for rows in (seen(1), opening()+opening()+seen(1),
                     pair("find_user_id_by_email", ok=False)+seen(1),
                     opening()+pair("outside")+seen(1),
                     opening()+seen(1)[:1]):
            self.assertEqual(process(rows)["calls"], 0)
        many = seen(1)
        many[0]["tool_calls"].extend(seen(2)[0]["tool_calls"])
        self.assertEqual(process(opening()+many+seen(1))["parallel_stop"], 1)
        mismatch = seen(1)
        mismatch[1]["id"] = "other"
        self.assertEqual(process(opening()+mismatch)["unconfirmed_stop"], 1)

    def test_only_confirmed(self):
        raw = opening()+pair("get_order_details", {"ignored": True})+seen(1)
        raw += pair("get_product_details", {}, False)
        with patch.object(bounds, "approved_item", wraps=bounds.approved_item) as inspected:
            self.assertEqual(process(raw)["calls"], 1)
            self.assertEqual(inspected.call_count, 1)

    def test_stage(self):
        history = opening()+seen(9)+seen(2)+seen(9)+seen(9)
        for cut in ([dict(role="user")], [dict(role="assistant", tool_calls=[])],
                    pair("get_order_details"), pair("calculate")):
            stats = process(history+cut+seen(9))
            self.assertEqual([stats[k] for k in ("calls", "stages", "recent", "slot", "unbounded")],
                             [5, 2, 1, 2, 2])

    def test_offsets(self):
        blob = json.dumps({"skip": [{"ignored": '\\"[]{}\\\\'}, {"id": 2}],
                           "v": ["same", "other", "same", []]}).encode()
        part = fields(blob, 0, b'"v"')[b'"v"']
        loc = list(array(blob, part))
        self.assertEqual(len(loc), 4)
        self.assertTrue(match(blob, (loc[0], loc[0]+6), (loc[2], loc[2]+6)))
        self.assertFalse(match(blob, (loc[0], loc[0]+6), (loc[1], loc[1]+7)))

    def test_anonymous_groups(self):
        rows = [{"task_id": str(i), "trial": j, "messages": opening()+seen(1)}
                for i in range(114) for j in (7, 6, 4, 5)]
        raw = json.dumps({"simulations": rows}).encode()
        records = bounds.collect([("one", raw), ("two", raw)])
        self.assertEqual(records["one_first"]["calls"], 114)
        self.assertEqual(records["two_repeat"]["calls"], 342)
        self.assertNotIn("synthetic", json.dumps(records))

    def test_brute(self):
        def search(path, prior):
            if not path:
                return 0
            return int(path[0] == prior)+max(search(path[1:], item) for item in (prior, path[0]))
        for size in range(7):
            for path in product(range(3), repeat=size):
                self.assertEqual(bounds.limits(path)[1], search(path, None))
