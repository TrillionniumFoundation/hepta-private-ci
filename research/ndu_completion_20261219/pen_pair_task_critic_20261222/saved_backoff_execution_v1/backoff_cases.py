"""Eight pure backoff cases. No model, file, fit, exp, or old qualification call."""
from fractions import Fraction as F
import unittest
import pen_constrained_backoff as core

def account():
    return dict(vertex_rows=0,coefficient_terms=0,error_terms=0)
def atoms(wide=False):
    return ([F(1),F(31,64),F(15,64)],[F(1),F(33,64),F(17,64)]) if wide else (
        [F(1),F(1,2),F(1,4)],[F(1),F(1,2),F(1,4)])
def checked(a,b,wide=False):
    lo,hi=atoms(wide)
    return core.gate(a,b,lo,hi,lambda:None,account())
def independent_vertices(base,new,lo,hi):
    n=len(base);answer=[]
    for vertex in range(n):
        mu=[F(511,512*n)+F(int(i==vertex),512) for i in range(n)]
        signed=[F(0)]*3
        for weight,old,now in zip(mu,base,new):
            signed[2-sum(now)]+=weight
            signed[2-sum(old)]-=weight
        lower=upper=F(0)
        for coefficient,l,u in zip(signed,lo,hi):
            pair=sorted((coefficient*l,coefficient*u))
            lower+=pair[0];upper+=pair[1]
        answer.append((lower,upper))
    return answer

class BackoffCases(unittest.TestCase):
    def test_01_original_word_identity_and_nonfinite_rejection(self):
        observed=[core.score_word(x) for x in
            ("0000000000000000","0000000000000080","000000000000f03f",
             "000000000000f0bf","0100000000000000")]
        self.assertEqual(observed,[F(0),F(0),F(1),F(-1),F(1,2**1074)])
        for invalid in ("000000000000f07f","010000000000f07f","000000000000F03F"):
            with self.assertRaises(ValueError):core.score_word(invalid)

    def test_02_threshold_equality_infinity_and_ties(self):
        left=(F(0),F(1),F(1,32))
        self.assertEqual([core.choose(left,i) for i in (4,8,12)],[0,2,2])
        right=(F(1),F(0),F(1,8))
        self.assertEqual([core.choose(right,i) for i in (2,3)],[1,2])
        self.assertEqual([core.choose((F(0),)*3,i) for i in (0,15)],[0,2])
        self.assertEqual([core.choose((F(1),F(2),F(0)),i) for i in range(16)],[2]*16)

    def test_03_shared_atoms_cancel_without_interval_ambiguity(self):
        old=[[0,0],[1,0],[1,1]];value=checked(old,old,True)
        self.assertEqual(value["moment_vertices"],[(F(0),F(0))]*3)
        self.assertEqual(value["per_output_error_support"],[F(0),F(0)])
        self.assertFalse(value["quality_passed"])
        self.assertEqual(value["moment_status"],"strict_improvement_ruled_out")

    def test_04_joint_gain_does_not_override_output_failure(self):
        value=checked([[1,0],[1,0]],[[0,0],[0,1]])
        self.assertTrue(value["strict_moment_improvement"])
        self.assertEqual(value["worst_moment_delta_upper"],F(-511,4096))
        self.assertEqual(value["per_output_error_support"],[F(-1),F(513,1024)])
        self.assertFalse(value["quality_passed"])

    def test_05_independent_same_mu_vertex_enumeration(self):
        old=[[1,1],[0,1],[0,0],[1,0]];new=[[0,1],[0,0],[1,0],[0,0]]
        lo,hi=atoms(True);value=checked(old,new,True)
        self.assertEqual(value["moment_vertices"],independent_vertices(old,new,lo,hi))
        n=len(old)
        for j in range(2):
            delta=[b[j]-a[j] for a,b in zip(old,new)]
            direct=max(sum((F(511,512*n)+F(int(i==k),512))*delta[i]
                           for i in range(n)) for k in range(n))
            self.assertEqual(value["per_output_error_support"][j],direct)

    def test_06_strict_objective_and_weak_error_constraints(self):
        value=checked([[1,1],[1,1]],[[0,1],[0,1]])
        self.assertTrue(value["quality_passed"])
        self.assertEqual(value["worst_moment_delta_upper"],F(-1,2))
        self.assertEqual(value["per_output_error_support"],[F(-1),F(0)])
        self.assertEqual(value["same_mu_CE_gain_lower"],F(1,10))

    def test_07_calibration_only_selection_and_honest_fallback(self):
        bad=checked([[1,0],[0,1]],[[1,0],[0,1]])
        good=checked([[1,1],[1,1]],[[0,1],[0,1]])
        rows=[dict(rule_id=i,gate=bad,test_hint=-i) for i in range(16)]
        fallback=core.select_calibration(rows)
        self.assertEqual(fallback["rule_id"],15)
        self.assertFalse(fallback["certified_improvement"])
        rows[2]["gate"]=good;rows[5]["gate"]=good
        self.assertEqual(core.select_calibration(rows)["rule_id"],2)
        rows[5]["test_hint"]=-1000000
        self.assertEqual(core.select_calibration(rows)["rule_id"],2)
        with self.assertRaises(ValueError):core.select_calibration(list(reversed(rows)))

    def test_08_test_phase_requires_both_completed_freezes(self):
        decision=dict(rule_id=2,certified_improvement=True)
        fields=dict(family_freeze_returns=1,selection_freeze_returns=1,
                    test_rows=0,test_read_attempts=0)
        self.assertTrue(core.admit_test_phase(decision,**fields))
        for key,value in (("family_freeze_returns",0),("selection_freeze_returns",0),
                          ("test_rows",1),("test_read_attempts",1)):
            changed=dict(fields);changed[key]=value
            with self.assertRaises(ValueError):core.admit_test_phase(decision,**changed)
        with self.assertRaises(ValueError):
            core.admit_test_phase(dict(rule_id=15,certified_improvement=False),**fields)

NAMES=tuple("test_"+name for name in (
    "01_original_word_identity_and_nonfinite_rejection",
    "02_threshold_equality_infinity_and_ties",
    "03_shared_atoms_cancel_without_interval_ambiguity",
    "04_joint_gain_does_not_override_output_failure",
    "05_independent_same_mu_vertex_enumeration",
    "06_strict_objective_and_weak_error_constraints",
    "07_calibration_only_selection_and_honest_fallback",
    "08_test_phase_requires_both_completed_freezes"))

def run_cases(record):
    record.update(schema="hepta.pen-pair.backoff-cases.v1",passed=False,started=[],
                  complete=[],errors=[],failures=[],tests_run=0)
    suite=unittest.TestSuite(BackoffCases(name) for name in NAMES)
    class Result(unittest.TestResult):
        def startTest(self,test):
            record["started"].append(test._testMethodName)
            super().startTest(test)
        def addSuccess(self,test):
            record["complete"].append(test._testMethodName)
            super().addSuccess(test)
    result=Result();suite.run(result)
    record.update(tests_run=result.testsRun,
        errors=[dict(case=t._testMethodName,trace=x) for t,x in result.errors],
        failures=[dict(case=t._testMethodName,trace=x) for t,x in result.failures])
    record["passed"]=(result.testsRun==8 and result.wasSuccessful() and
                       record["started"]==record["complete"]==list(NAMES))
    return record
