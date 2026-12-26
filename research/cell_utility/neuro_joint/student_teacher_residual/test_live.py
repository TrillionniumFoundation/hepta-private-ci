from unittest import TestCase
from . import live as l
from .test_tree import record


class Comparisons(TestCase):
    def test_delta(self):
        good = dict(correct=1,reads=2)
        bad = dict(correct=0,reads=3)
        self.assertEqual(l.delta(bad,good,2),dict(added=1,lost=0,extra_reads=0,saved_reads=1,
                                                 changed_calls=2,affected=1))
        self.assertEqual(l.delta(good,bad,2),dict(added=0,lost=1,extra_reads=1,saved_reads=0,
                                                 changed_calls=2,affected=1))
        self.assertEqual(len(set(l.PRIMARY)),13)
        self.assertNotIn(l.f.MAIN,l.PRIMARY)

    def test_choice_does_not_change_cost(self):
        data = [record(i,i%3,(0,1)) for i in range(12)]
        report,tables = l.f.train(data)
        for budget in l.a.BUDGETS:
            row = report[str(budget)]
            self.assertEqual(row["choose"]["raw_reads"],row["fixed"]["raw_reads"])
            self.assertEqual(tables[budget,"fixed"],{})
            self.assertGreaterEqual(row["choose"]["raw_hits"],row["fixed"]["raw_hits"])
            if budget>1:
                self.assertGreater(row["choose"]["raw_hits"],row["fixed"]["raw_hits"])
