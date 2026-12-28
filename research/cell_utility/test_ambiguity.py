import unittest
from ambiguity import bound, teacher_conflict


class Ambiguity(unittest.TestCase):
    def test_equal_task_weights(self):
        rows = [(1, (0,), 1)]*9 + [(2, (0,), 0)]
        self.assertEqual(bound(rows, 1)["exact"], ["1", "2"])
        self.assertEqual(bound(rows, 1)["rows_in_conflicts"], 10)

    def test_delayed_observation_resolves_conflict(self):
        rows = [(1, (0, 2, 3), 0), (2, (1, 2, 3), 1)]
        self.assertEqual(bound(rows, 1)["ceiling"], 0.5)
        self.assertEqual(bound(rows, 2)["ceiling"], 0.5)
        self.assertEqual(bound(rows, None)["ceiling"], 1.)

    def test_duplicate_tasks_and_empty(self):
        rows = [(1, (0,), 0), (1, (0,), 1), (2, (0,), 0)]
        self.assertEqual(bound(rows, None)["exact"], ["3", "4"])
        for records, horizon in (([], 1), ([(1, (), 1)], 1), (rows, 3)):
            with self.assertRaises(ValueError):
                bound(records, horizon)

    def test_cross_teacher_disagreement(self):
        first = [(1, (0,), 1), (1, (2,), 0), (1, (2,), 1)]
        second = [(2, (0,), 0), (2, (2,), 1), (2, (3,), 1)]
        self.assertEqual(teacher_conflict(first, second), dict(shared=2, disjoint_support=1,
                         individually_unanimous=1, disagree_when_unanimous=1))
