import json
from types import SimpleNamespace
import unittest

if __package__:
    from . import overlap
else:
    import overlap


class TestOverlap(unittest.TestCase):
    def test_typed_argument_scope(self):
        calls = [{"arguments": a} for a in (
            {"user_id": "synthetic"}, {"order_id": "synthetic"}, {"reservation_id": ""},
        )]
        ep = {"messages": [{"role": "assistant", "tool_calls": calls},
                           {"role": "user", "tool_calls": [{"arguments": {"user_id": "ignored"}}]}]}
        self.assertEqual(overlap.identifiers("airline", ep), {("user_id", "synthetic")})
        self.assertEqual(overlap.identifiers("retail", ep),
                         {("user_id", "synthetic"), ("order_id", "synthetic")})

    def test_reject_uneven_trials_at_fixed_total(self):
        roots = [overlap.prefix.task_root("retail", k) for k in (1, 2)]
        episodes = [{"task_id": k, "trial": j} for k in (1, 2) for j in range(4)]
        overlap.check_trials("retail", roots, episodes)
        episodes[0] = {"task_id": 2, "trial": 4}
        with self.assertRaises(ValueError):
            overlap.check_trials("retail", roots, episodes)

    def test_filter_full_task_then_rows(self):
        steps = {"a": [SimpleNamespace(x=(1,), y=0)],
                 "b": [SimpleNamespace(x=(0,), y=0), SimpleNamespace(x=(1,), y=1)]}
        groups = {"a": dict(target=[0], parent=[0], reference=[0], candidate=[1]),
                  "b": dict(target=[0, 1], parent=[0, 0], reference=[0, 0], candidate=[1, 1])}
        seen = {("user_id", "synthetic-id")}
        result = overlap.audit("retail", groups, seen, {(0,)}, {"a": seen, "b": set()}, steps)
        self.assertEqual(result["unseen_entities"]["steps"], 2)
        self.assertEqual(result["unseen_features"]["tasks"], 2)
        self.assertEqual(result["both"]["macro"], dict(candidate=1., reference=0., parent=0.))
        self.assertNotIn("synthetic-id", json.dumps(result))
        groups["b"]["target"].reverse()
        with self.assertRaisesRegex(ValueError, "target order"):
            overlap.audit("retail", groups, seen, {(0,)}, {"a": seen, "b": set()}, steps)

    def test_conflicting_targets_contribute(self):
        rows = {"a": [(0, (1, 1, 0)), (0, (0, 0, 1)), (1, (0, 0, 1))], "empty": []}
        self.assertEqual(overlap.score(rows)["macro"]["candidate"], 2/3)
        self.assertEqual(overlap.score(rows, equal_features=True)["macro"]["candidate"], .75)
        self.assertIsNone(overlap.score({"empty": []})["comparisons"])

    def test_transitive_entity_components(self):
        rows = {t: [(0, (1, 1, int(t < 4)))] for t in range(1, 5)}
        entities = {1: {"a"}, 2: {"a", "b"}, 3: {"b"}, 4: set()}
        groups = overlap.components(entities, rows)
        result = overlap.score(rows, clusters=groups)
        self.assertEqual(result["groups"], 2)
        self.assertEqual(result["macro"]["candidate"], .5)
        self.assertEqual(result["comparisons"]["reference"]["leave_one_out_range"], [-1, 0])

    def test_decline_unrelated_panel(self):
        fake = dict(schema="fake", models={}, groups=[], training=[], calibration=[])
        with self.assertRaisesRegex(ValueError, "different study"):
            overlap.run(None, fake)


if __name__ == "__main__":
    unittest.main()
