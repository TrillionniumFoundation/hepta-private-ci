from copy import deepcopy
import json
import unittest

from .freeze import HERE
from .visibility import agent_view, aligned, first_action


def episode():
    return dict(task_id="example", trial=0, messages=[
        dict(role="assistant", content="Hello"),
        dict(role="user", tool_calls=[dict(name="local")]),
        dict(role="tool", requestor="user", content="private"),
        dict(role="user", content="Ready"),
        dict(role="assistant", tool_calls=[dict(name="lookup")]),
        dict(role="tool", requestor="assistant"),
        dict(role="assistant", content="Done"),
    ])


class VisibilityTests(unittest.TestCase):
    def test_user_side_events_removed_without_mutation(self):
        ep = episode()
        original = deepcopy(ep)
        [projected] = agent_view([ep])
        self.assertEqual(projected["messages"], ep["messages"][:1] + ep["messages"][3:])
        self.assertEqual(ep, original)
        self.assertEqual(agent_view([projected]), [projected])

    def test_alignment_and_feature_shift(self):
        views, y, _, audit = aligned([episode()])
        self.assertEqual(y.tolist(), [1, 0])
        self.assertEqual(views["bus"][:, 0].tolist(), views["agent"][:, 0].tolist())
        self.assertEqual((audit["excluded_user_requests"], audit["excluded_user_returns"]), (1, 1))
        self.assertGreater(audit["modified"], 0)

    def test_no_silent_imputation(self):
        ep = episode()
        del ep["messages"][2]["requestor"]
        with self.assertRaisesRegex(ValueError, "unknown tool recipient"):
            agent_view([ep])
        ep = episode()
        del ep["messages"][3]
        with self.assertRaisesRegex(ValueError, "scoring population"):
            aligned([ep])

    def test_first_bit_requires_a_prior_unscored_action(self):
        [visible] = agent_view([episode()])
        self.assertEqual(first_action(visible), (0, [(1, 0), (0, 0)]))
        visible["messages"][0] = dict(role="assistant", tool_calls=[dict(name="first")])
        self.assertEqual(first_action(visible), (1, [(1, 1), (0, 1)]))
        with self.assertRaisesRegex(ValueError, "no unscored"):
            first_action(dict(messages=visible["messages"][1:]))

    def test_all_budgets_aligned(self):
        results = json.loads((HERE / "visibility.json").read_bytes())
        for report in results["workflow"].values():
            for n, views in report["levels"].items():
                self.assertEqual(set(views), {"agent_to_agent", "agent_to_bus", "bus_to_agent", "bus_to_bus"})
                for name in ("remaining", "common"):
                    primaries = [v[name]["primary"] for v in views.values()]
                    self.assertEqual(len(set(p["steps"] for p in primaries)), 1)
                    for p in primaries:
                        self.assertEqual(p["win"] + p["tie"] + p["loss"], 38 if name == "common" else 114-int(n))
