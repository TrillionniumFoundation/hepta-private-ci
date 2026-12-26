from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import features as f, train


def issue(code, order="#A"):
    return dict(role="assistant", tool_calls=[dict(id=code, name="get_order_details",
                                                    arguments=dict(order_id=order))])


def returned(code, payload, error=False):
    return dict(role="tool", id=code, error=error, content=json.dumps(payload))


class Fields(unittest.TestCase):
    def test_visible_prefix(self):
        common = [
            dict(role="user", content="I need to cancel both orders with a Red Shirt."),
            dict(role="assistant", tool_calls=[dict(id="p", name="get_user_details", arguments={})]),
            returned("p", dict(user_id="test", orders=["#A", "#B"])),
        ]
        def context(last):
            rows = list(f.project(dict(task_id="case", messages=common + [last])))
            return rows[-1]
        hit, skip = context(issue("a")), context(dict(role="assistant", content="ask"))
        self.assertEqual(hit.flags, skip.flags)
        self.assertEqual(hit.context, skip.context)
        self.assertNotEqual(hit.target, skip.target)
        self.assertIn("u_multiple", hit.flags)
        self.assertNotIn("t_read_one", hit.flags)
        response = dict(user_id="test", order_id="#A", status="pending", items=[dict(name="Red Shirt")])
        common.extend([issue("a"), returned("a", response)])
        later = context(issue("b", "#B"))
        self.assertIn("t_matches_manage", later.flags)
        self.assertIn("t_product_and_status", later.flags)
        common[-1] = returned("a", response, error=True)
        failed = context(issue("b", "#B"))
        self.assertNotIn("t_has_pending", failed.flags)
        self.assertIn("t_read_one", failed.flags)
        self.assertNotIn("t_waiting", failed.flags)

    def test_split(self):
        obs = f.r.batch.Observation(("#A", "#B"), frozenset(), (), "known")
        context = f.r.Context(obs, "tool", "order", False)
        key = context.state("1001")
        cases = [f.Example(i, context, frozenset(), frozenset()) for i in range(3)]
        cases += [f.Example(i, context, frozenset({"#A"}), frozenset({"u_multiple"})) for i in range(3, 6)]
        baseline = {key:"none"}
        owners = {i:i for i in range(6)}
        fitted = train.fit(cases, owners, baseline)
        self.assertEqual(fitted["tool"], {})
        self.assertEqual(fitted["joint"][key]["actions"], ["none", "first"])
        self.assertEqual(train.policy(context, {"u_multiple"}, baseline, fitted["joint"]), {"#A"})
        self.assertEqual(train.fit(cases[:-1], owners, baseline)["joint"], {})

    def test_frozen(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        for key, stamp in lock["sources"].items():
            self.assertEqual(sha256((train.HERE/key).read_bytes()).hexdigest(), stamp)
        for row in lock["splits"].values():
            for name, models in row.items():
                for update in models.values():
                    self.assertGreaterEqual(min(update["support"]), 3)
                    self.assertGreaterEqual(F(update["gain"]), F(1, 1000))
                    self.assertIn(update["flag"], train.ARMS[name])
