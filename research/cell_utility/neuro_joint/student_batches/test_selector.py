from hashlib import sha256
import json
import unittest

from . import train, selector as s


def event(name, uid, order=""):
    return dict(name=name, id=uid, arguments=dict(order_id=order))


def returned(uid, payload):
    return dict(role="tool", id=uid, error=False, content=json.dumps(payload))


class Scope(unittest.TestCase):
    def test_messages(self):
        ep = dict(task_id="task", messages=[
            dict(role="assistant", tool_calls=[event(s.PROFILE, "u")]),
            returned("u", dict(user_id="A", orders=["#A", "#B"])),
            dict(role="assistant", tool_calls=[event(s.READ, "a", "#A"), event(s.READ, "b", "#B")]),
            returned("b", dict(user_id="A", order_id="#B")),
            dict(role="assistant", tool_calls=[event(s.READ, "2", "#A")]),
            returned("a", dict(user_id="A", order_id="#A")),
            dict(role="assistant", tool_calls=[event(s.PROFILE, "v")]),
            returned("v", dict(user_id="B", orders=["#X"])),
            dict(role="assistant", tool_calls=[event(s.READ, "3", "#X")]),
        ])
        first, second, third = list(s.project(ep))
        self.assertEqual(first.context.past, frozenset())
        self.assertEqual(second.context.past, {"#B"})
        self.assertEqual(third.context.scope, "conflict")
        self.assertEqual(s.options(third.context)[1]["first"], frozenset())
        stat = s.structure([first, second, third])
        self.assertEqual(stat["calls"], 4)
        self.assertEqual(stat["single_upper"], 3)
        self.assertEqual(stat["scoped_single_upper"], 2)

    def test_permutation(self):
        obs = s.Observation(("a", "b", "c"), frozenset({"b"}), ("a", "c"), "known")
        a, left = s.options(obs)
        b, right = s.options(obs, True)
        self.assertEqual(a, b)
        for k in s.SET:
            self.assertEqual(left[k], right[k])
        self.assertNotEqual(left["first_unread"], right["first_unread"])
        self.assertEqual(left["last_mention"], right["last_mention"])

    def test_no_future(self):
        ep = dict(task_id="task", messages=[
            dict(role="assistant", tool_calls=[event(s.READ, "early", "#A"), event(s.PROFILE, "p")]),
            returned("p", dict(user_id="X", orders=["#A"])),
        ])
        self.assertEqual(list(s.project(ep))[0].context.scope, "missing")

    def test_multiplicity(self):
        obs = s.Observation(("a", "b"), frozenset(), (), "known")
        summary = s.structure([s.Batch("a", obs, ("b", "a", "a"), "only_read")])
        self.assertEqual(summary["single_upper"], 2)
        self.assertEqual(summary["duplicate_calls"], 1)
        self.assertEqual(summary["indexed_set"], 1)
        self.assertEqual(summary["indexed_sequence"], 0)

    def test_training(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        for name, digest in lock["sources"].items():
            self.assertEqual(sha256((train.HERE/name).read_bytes()).hexdigest(), digest)
        self.assertEqual(set(lock["policies"]), set("1234567"))
        for choices in lock["policies"].values():
            self.assertTrue(set(choices["set"].values()) <= set(s.SET))
            self.assertTrue(set(choices["position"].values()) <= set(s.RULES))
