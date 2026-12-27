import unittest
from .score import assess, SCORES, EXTRA


class Scores(unittest.TestCase):
    def test_both_gates(self):
        row=[0]*len(SCORES+EXTRA)
        row[0]=row[14]=1
        row[15]=3
        row[20]=True
        result=assess({"claude/service_issue/3":dict(grants=[row]*8,methods={"backoff":[0]})})
        self.assertEqual(result,[[1]*7]*64)

    def test_excludes_averages(self):
        self.assertEqual(assess({"gpt/all/5":{}}),[[0]*7]*64)
