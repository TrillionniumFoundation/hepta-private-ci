"""Negative tests with generated records only."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from range_review import check_typed, read
from range_diff import differences


def inputs():
    b = [dict(base_id=i,reference=dict(converged=True),root_error=0.,mean_error=0.,
              variance_error=0.,implicit_residual=0.) for i in range(256)]
    d = [dict(derivative_error=0.,monotonicity_margin=0.,contraction_slack=0.) for _ in range(192)]
    maxima = dict(derivative_error=0.,root_error=0.,mean_error=0.,variance_error=0.,
                  implicit_residual=0.,monotonicity_violation=0.,contraction_violation=0.)
    summary = dict(passed=True,base_cases=256,rust_rows=832,derivative_checks=192,maxima=maxima,
                   training_steps=0,all_roundoff_error_bound=None)
    scalar = dict(summary,base_results=b,derivative_results=d)
    review = dict(passed=True,schema="hepta.moment-ndu-range-v2-qualification.v1",numerical=summary,
                  old_profiles=8,old_profiles_rejected=8,training_steps=0,all_roundoff_error_bound=None)
    old = [dict(profile_id=i,exit_code=1,stderr="InvalidProfile",stdout="",rejected=True)
           for i in range(8)]
    return review,scalar,old


class Tests(unittest.TestCase):
    def test_schema(self):
        a,b,c = inputs()
        self.assertEqual(len(check_typed(a,b,c)),64)
        for patch in [dict(passed=1),dict(schema="unknown"),dict(passed=False),
                      dict(all_passed=True),dict(training_steps=1)]:
            with self.assertRaises(ValueError):
                check_typed({**a,**patch},b,c)

    def test_lying_maximum(self):
        a,b,c = inputs()
        b["derivative_results"][7]["monotonicity_margin"] = -1e-3
        with self.assertRaises(ValueError):
            check_typed(a,b,c)

    def test_old(self):
        a,b,c = inputs()
        c[-1]["exit_code"]=0
        with self.assertRaises(ValueError):
            check_typed(a,b,c)

    def test_malformed(self):
        with TemporaryDirectory() as tmp:
            for line in ('{"a":1,"a":1}', '{"a":NaN}'):
                p=Path(tmp)/"obj"
                p.write_text(line)
                with self.assertRaises(ValueError):
                    read(p)

    def test_structural(self):
        _,x,_ = inputs()
        y=copy.deepcopy(x)
        y["base_results"][-1]["base_id"]=4
        with self.assertRaises(ValueError):
            differences(x,y)
        y=copy.deepcopy(x)
        y["derivative_results"].pop()
        with self.assertRaises(ValueError):
            differences(x,y)


if __name__=="__main__":
    unittest.main()
