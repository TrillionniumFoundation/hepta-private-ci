from collections import Counter
from hashlib import sha256
import json
import unittest

from . import visible as v, train


def sample():
    return dict(task_id="simulated", reward_info=dict(reward=1), messages=[
        dict(role="user", content="My name is Blue Example. My ZIP is 12345."),
        dict(role="assistant", content="a@example.invalid", tool_calls=[
            dict(name=v.env.LABELS[0], arguments=dict(email="a@example.invalid")),
            dict(name=v.env.LABELS[2], arguments=dict(order_id="#W100000"))]),
        dict(role="tool", content='{"email":"a@example.invalid"}', error=True),
        dict(role="tool", content='{"order_id":"#W100000"}', error=False),
        dict(role="assistant", tool_calls=[
            dict(name=v.env.LABELS[2], arguments=dict(order_id="#W100000"))])])


class Visible(unittest.TestCase):
    def test_only_observed_events(self):
        first, sibling, last = list(v.project(sample()))
        self.assertEqual(first.fields, sibling.fields)
        self.assertEqual(first.fields["user.family.first"], "Example")
        self.assertEqual(first.supported["email"], "absent")
        self.assertEqual(first.hindsight["email"], "absent")
        self.assertEqual(sibling.supported["order_id"], "absent")
        self.assertEqual(sibling.hindsight["order_id"], "tool")
        self.assertNotIn("order.id.last", sibling.fields)
        self.assertEqual(last.fields["order.id.last"], "#W100000")
        self.assertEqual(last.supported["order_id"], "tool")

    def test_counterfactual_suffix(self):
        record = sample()
        old = list(v.project(record))
        record["messages"].append(dict(role="user", content="a@example.invalid"))
        new = list(v.project(record))
        self.assertEqual(train.votes(old), train.votes(new))
        self.assertEqual(train.atoms(old), train.atoms(new))
        self.assertNotEqual(old[0].hindsight, new[0].hindsight)

    def test_visibility(self):
        self.assertEqual(v.classify("Case", ["caseproof"], ["cased"]), "absent")
        self.assertEqual(v.classify("  ", [" "], []), "empty")
        self.assertEqual(v.classify(("X", "X"), ["x"], ["x"]), "absent")
        self.assertEqual(v.classify(("X", "X"), ["x", "x"], ["x"]), "user")
        self.assertEqual(v.classify("A b", ["a b"], ["a b"]), "both")

    def test_vote_balance(self):
        item = list(v.project(sample()))[-1]
        self.assertEqual(train.votes([item]), train.votes([item]*5))
        votes = Counter({(2, "order_id", "z", 1): 3, (2, "order_id", "z", 0): 1,
                         (2, "order_id", "a", 1): 2})
        self.assertEqual(train.learn(votes)[2]["order_id"], "a")
        self.assertIsNone(train.learn(train.votes([item]))[2]["order_id"])

    def test_frozen(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        for path, stamp in lock["sources"].items():
            self.assertEqual(sha256((train.HERE/path).read_bytes()).hexdigest(), stamp)
        self.assertEqual(set(lock["models"]), set("01234567"))
        freq = lock["union"]["frequency"]
        self.assertEqual(sum(freq.values()), lock["union"]["total"])
        self.assertEqual(freq["1"], sum(x["exclusive"] for x in lock["union"]["sources"].values()))
        for item in lock["exposure"].values():
            cnt = item["slots"]
            self.assertEqual(cnt["total"], sum(cnt.get(k, 0) for k in v.CATEGORIES))
            self.assertLessEqual(cnt.get("future_only", 0), cnt.get("absent", 0))
