from unittest import TestCase

from . import match as m


class Match(TestCase):
    def test_three_owners(self):
        example = [(k,str(i),str(i%3),0) for k in range(2) for i in range(3)]
        pool = example+[(1,"8","extra",0)]
        chosen,details = m.matched(example,pool)
        self.assertEqual(details["best_distance"],0)
        self.assertEqual(chosen["by_ordinal"],example)
        self.assertEqual(m.frequency(chosen["by_ordinal_and_owners"]),[2]*3)

    def test_no_solution(self):
        example = [(k,str(i),str(i%3),0) for k in range(2) for i in range(3)]
        pool = [row for row in example if row[0]==1]
        chosen,details = m.matched(example,pool)
        self.assertEqual(details["feasible"],0)
        self.assertFalse(any(chosen.values()))

    def test_label_blind(self):
        source = [(k,str(i),str(i%3),0) for k in range(2) for i in range(3)]
        additions = [(1,"1x","extra",2)]
        altered = [(*row[:3],1) for row in source+additions]
        a,first = m.matched(source,source+additions)
        b,second = m.matched(source,altered)
        self.assertEqual(first,second)
        for key in a:
            self.assertEqual([x[:3] for x in a[key]],[x[:3] for x in b[key]])
