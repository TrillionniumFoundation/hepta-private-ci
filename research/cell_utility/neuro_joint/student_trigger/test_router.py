from dataclasses import replace
from hashlib import sha256
import json
import unittest

from . import router as r, train


class Triggers(unittest.TestCase):
    def test_blind_current_action(self):
        common = [
            dict(role="user", content="Please check."),
            dict(role="assistant", tool_calls=[dict(id="x", name=r.batch.PROFILE, arguments={})]),
            dict(role="tool", id="x", error=False, content=json.dumps(dict(user_id="u", orders=["a", "b"]))),
        ]
        def test_event(name):
            e = dict(role="assistant", tool_calls=[dict(id="z", name=name, arguments={"order_id": "b"})])
            return list(r.prefix(dict(task_id="a", messages=[*common, e])))
        positive = test_event(r.batch.READ)
        negative = test_event("other")
        self.assertEqual(positive[-1].context, negative[-1].context)
        self.assertNotEqual(positive[-1].target, negative[-1].target)
        self.assertEqual(r.collision([positive[-1], negative[-1]])["known"]["mixed"], 1)
        self.assertEqual(positive[0].context.observed.scope, "missing")
        self.assertEqual(positive[1].context.observed.scope, "known")

    def test_onset_reset_after_read(self):
        ep = dict(task_id="task", messages=[
            dict(role="user", content="test"),
            dict(role="assistant", tool_calls=[dict(name=r.batch.READ, id="a", arguments={"order_id":"a"})]),
            dict(role="assistant", content="one"),
            dict(role="user", content="test"),
            dict(role="assistant", content="two")])
        self.assertEqual([t.context.new_user for t in r.prefix(ep)], [True, False, True])

    def test_damage(self):
        self.assertEqual(r.errors(set(),set()), (0, 1, 0))
        self.assertEqual(r.errors({"A"},{"A"}), (1, 1, -1))
        self.assertEqual(r.errors({"A","B"},{"A"}), (-1, 0, -2))
        self.assertEqual(r.errors({"A"},{"A","B"}), (0, 0, -1))

    def test_hard_cases(self):
        ctx = r.Context(r.batch.Observation(("a", "b"), frozenset(), (), "known"), "tool", "profile", True)
        a = r.Turn("task", ctx, frozenset({"a"}))
        b = replace(a, target=frozenset())
        values = r.tally([a, b], {"task": "owner"})
        tables = {k: values for k in train.SOURCES}
        tree = r.fit(tables)
        self.assertEqual(r.decide(ctx, tree), frozenset())
        tree = r.fit({k: r.tally([a, a, b], {"task": "owner"}) for k in train.SOURCES})
        self.assertEqual(r.decide(ctx, tree), {"a"})
        self.assertEqual(r.decide(ctx, {}), frozenset())

    def test_integrity(self):
        x = json.loads((train.HERE/"lock.json").read_bytes())
        for k, v in x["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(), v)
        for model in x["models"].values():
            self.assertTrue(set(model["unordered"].values()) <= set(r.batch.SET))
