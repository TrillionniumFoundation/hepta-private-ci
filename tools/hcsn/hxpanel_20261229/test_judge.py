"""Counterfactual harness for the scorer. No network input or admission artifact."""
from datetime import timedelta
from collections import defaultdict
import unittest
from .judge import START, STOP, FORECAST, frozen, eligible, score, utc


def fixture(panel):
    raw=defaultdict(list)
    i=0
    for item in panel:
        if "history" not in item:
            continue
        k=item["workflow"]
        for j in range(4):
            time=(utc(START)+timedelta(seconds=j+1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            raw[item["repo"]].append([-(i+1),k,START,time,"failure" if j==0 else "success",1])
            i+=1
    return dict(forecast=FORECAST,start=START,end=STOP,
                by_repo={r:[dict(start=START,end=STOP,pages=1,total=len(v),rows=v)] for r,v in raw.items()})


class Judge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel,cls.pred=frozen()

    def test_paired(self):
        source=fixture(self.panel)
        result=score(self.panel,self.pred,source,utc(STOP))
        self.assertEqual((result["n"],result["failures"]),(268,67))
        self.assertTrue(result["coverage"])
        self.assertEqual(len(result["comparisons"]),11)
        self.assertEqual(result["brier"]["outer"],result["brier"]["fixed"])
        self.assertEqual([t["flows"] for t in result["segments"]],[67,67])

    def test_late_or_partial(self):
        source=fixture(self.panel)
        source["by_repo"][next(iter(source["by_repo"]))]=None
        result=score(self.panel,self.pred,source,utc(STOP))
        self.assertIsNone(result["stable"])
        with self.assertRaises(ValueError):
            score(self.panel,self.pred,source,utc(STOP)-timedelta(seconds=1))

    def test_exclusions(self):
        def row(i,t,attempt=1):
            return [i,1,START,t,"success",attempt]
        parts=[dict(start=START,end=STOP,pages=1,total=6,rows=[
            row(1,START),row(2,START),row(3,STOP,2),row(4,STOP),row(4,START),row(5,STOP)])]
        self.assertEqual(eligible(parts,{1})[1],[(STOP,5,1)])
        parts[0]["total"]=103
        with self.assertRaises(ValueError):
            eligible(parts,{1})
