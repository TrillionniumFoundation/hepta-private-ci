"""Independent exact-series oracle checks for the rational control bound."""
import hashlib, io, json, math, platform, sys, time, unittest
from pathlib import Path
from fractions import Fraction as F
import shared_control_rational_bound as verifier
from shared_moment_reachability import moments_from_rows, empty_moments
from log1p_rational_oracle import log1p_interval, exp_interval, scalar_error_upper_squared
ROOT=Path(__file__).resolve().parent
METRICS={}
def scalar_stats(delta):
    return moments_from_rows([[1]],[[1+delta]],coordinate_contract='rational-scalar-oracle')
def frac(report,key):return F(report[key])
def interval_square(lo,hi):
    return (F(0) if lo<=0<=hi else min(lo*lo,hi*hi),max(lo*lo,hi*hi))
def pins():
    result={}
    for name in ('shared_control_rational_bound.py','shared_moment_reachability.py','log1p_rational_oracle.py','independent_post_oracles.py'):
        b=(ROOT/name).read_bytes()
        result[name]={'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
    return result
class PostOracles(unittest.TestCase):
    def test_sqrt_bounds_and_minimal_dyadic_ceiling(self):
        values=[F(0),F(1),F(1,4),F(2),F(3,7),F(1,10**100),F((2**90+1)**2,2**100),F(2**80-1,2**80),F(2**80+1,2**80)]
        total=0
        for bits in (16,64,160):
            for value in values:
                upper=verifier.sqrt_upper(value,bits);step=F(1,2**bits)
                self.assertGreaterEqual(upper*upper,value)
                if upper:self.assertLess((upper-step)**2,value)
                total+=1
        METRICS['sqrt']={'exact_integer_cases':total,'precision_bits':[16,64,160]}
    def test_independent_log_intervals_certified_by_exp_series(self):
        widths=[]
        for delta in (F(-7,320),F(-1,100),F(0),F(1,100),F(7,320)):
            lo,hi=log1p_interval(delta)
            exp_lo=exp_interval(lo);exp_hi=exp_interval(hi)
            self.assertLessEqual(exp_lo[1],1+delta)
            self.assertGreaterEqual(exp_hi[0],1+delta)
            widths.append({'delta':str(delta),'log_width_rounded_for_display':float(hi-lo)})
        METRICS['independent_log_brackets']={'all_checks_exact_fraction':True,'cases':widths}
    def test_scalar_parameter_field_energy_and_row_error(self):
        rows=[];duration=F(7,10)
        for delta in (F(-7,320),F(-1,100),F(0),F(1,100),F(7,320)):
            q=F.from_float(math.log1p(float(delta)))
            answer=verifier.bound_stored_control(scalar_stats(delta),[[q]],duration=duration)
            r=answer.report
            self.assertTrue(r['valid_error_bound']);self.assertTrue(r['projected_accuracy_accepted'])
            eps=frac(r,'projected_parameter_error_upper')
            error_squared=scalar_error_upper_squared(q,delta)
            self.assertGreaterEqual(eps*eps,error_squared)
            field=frac(r,'projected_field_uniform_error_upper')
            self.assertGreaterEqual(field*field,error_squared/(duration*duration))
            lo,hi=log1p_interval(delta);elo,ehi=interval_square(lo,hi)
            energy=frac(r,'projected_energy_exact');margin=frac(r,'projected_energy_absolute_error_upper')
            self.assertLessEqual(energy-margin,elo/(2*duration))
            self.assertGreaterEqual(energy+margin,ehi/(2*duration))
            if delta:
                exp_lo,exp_hi=exp_interval(q)
                actual_row_upper=max((exp_lo-(1+delta))**2,(exp_hi-(1+delta))**2)
                bound=frac(r,'projected_original_rows_endpoint_frobenius_error_upper')
                self.assertGreaterEqual(bound*bound,actual_row_upper)
            rows.append({'delta':str(delta),'parameter_bound':str(eps),'accepted':r['projected_accuracy_accepted']})
        METRICS['scalar_certificates']={'exact_oracle_checks':True,'cases':rows}
    def test_noncoordinate_projector_and_raw_subject_separation(self):
        delta=F(1,100);v=[1,2,3]
        stats=moments_from_rows([v],[[z*(1+delta) for z in v]],coordinate_contract='noncoordinate-rank-one')
        q=F.from_float(math.log1p(float(delta)))
        raw=[[q if i==j else F(0) for j in range(3)] for i in range(3)]
        answer=verifier.bound_stored_control(stats,raw);r=answer.report
        expected=tuple(tuple(q*F(v[i]*v[j],14) for j in range(3)) for i in range(3))
        self.assertEqual(answer.projected_initial_matrix,expected)
        self.assertTrue(r['projected_accuracy_accepted']);self.assertFalse(r['raw_accuracy_accepted'])
        err=scalar_error_upper_squared(q,delta)
        projected=frac(r,'projected_parameter_error_upper');raw_bound=frac(r,'raw_parameter_error_upper')
        self.assertGreaterEqual(projected*projected,err)
        self.assertGreaterEqual(raw_bound*raw_bound,2*q*q+err)
        self.assertEqual(frac(r,'projection_distance_squared'),2*q*q)
        lo,hi=log1p_interval(delta);elo,ehi=interval_square(lo,hi)
        energy=frac(r,'raw_energy_exact');margin=frac(r,'raw_energy_absolute_error_upper')
        self.assertLessEqual(energy-margin,elo/2);self.assertGreaterEqual(energy+margin,ehi/2)
        exp_lo,exp_hi=exp_interval(q)
        endpoint_error=max((exp_lo-(1+delta))**2,(exp_hi-(1+delta))**2)
        rows_bound=frac(r,'projected_original_rows_endpoint_frobenius_error_upper')
        self.assertGreaterEqual(rows_bound*rows_bound,14*endpoint_error)
        raw_flow_squared=2*max((exp_lo-1)**2,(exp_hi-1)**2)+endpoint_error
        raw_flow_bound=frac(r,'raw_flow_uniform_error_upper')
        self.assertGreaterEqual(raw_flow_bound*raw_flow_bound,raw_flow_squared)
        METRICS['noncoordinate_projection']={'rank':r['rank'],'projected_accepted':r['projected_accuracy_accepted'],'raw_accepted':r['raw_accuracy_accepted'],'projection_distance_squared':r['projection_distance_squared'],'projected_parameter_upper':r['projected_parameter_error_upper'],'raw_parameter_upper':r['raw_parameter_error_upper']}
    def test_bad_candidate_and_accuracy_rejection_are_separate(self):
        answer=verifier.bound_stored_control(scalar_stats(F(1,100)),[[F(0)]],requested_parameter_error=F(1,10**14))
        r=answer.report
        self.assertTrue(r['valid_error_bound'])
        self.assertFalse(r['raw_accuracy_accepted']);self.assertFalse(r['projected_accuracy_accepted'])
        bound=frac(r,'projected_parameter_error_upper')
        self.assertGreaterEqual(bound*bound,scalar_error_upper_squared(F(0),F(1,100)))
        self.assertEqual(frac(r,'exponential_product_operator_tail_upper'),0)
        METRICS['valid_but_inaccurate']={'valid':True,'accepted':False,'parameter_upper':str(bound)}
    def test_identity_nonzero_candidate_and_rank_zero(self):
        nonzero=verifier.bound_stored_control(scalar_stats(F(0)),[[F(1,100)]])
        r=nonzero.report
        self.assertEqual(frac(r,'projected_energy_exact'),F(1,20000))
        self.assertGreaterEqual(frac(r,'projected_parameter_error_upper'),F(1,100))
        self.assertIsNone(r['exponential_product_operator_tail_upper'])
        zero=verifier.bound_stored_control(empty_moments(3,coordinate_contract='empty'),[[F(0) for j in range(3)]for i in range(3)])
        self.assertEqual(frac(zero.report,'raw_parameter_error_upper'),0)
        self.assertTrue(zero.report['projected_accuracy_accepted'])
        METRICS['identity']={'nonzero_tail_not_used':True,'rank_zero_error':zero.report['raw_parameter_error_upper']}
    def test_rejections_and_explicit_binary64_conversion(self):
        stats=scalar_stats(F(1,100))
        raw=[[math.nextafter(.01,1.)]]
        converted=verifier.rationalize_binary64_matrix(raw)
        self.assertEqual(converted[0][0],F.from_float(raw[0][0]))
        with self.assertRaises(ValueError):verifier.bound_stored_control(stats,raw)
        with self.assertRaises(ValueError):verifier.rationalize_binary64_matrix([[True]])
        with self.assertRaises(ValueError):verifier.rationalize_binary64_matrix([[float('nan')]])
        with self.assertRaises(verifier.ExactControlPreconditionError):verifier.bound_stored_control(stats,[[F(1,10)]])
        with self.assertRaises(verifier.ExactControlPreconditionError):verifier.bound_stored_control(scalar_stats(F(3,100)),[[F(0)]])
        with self.assertRaises(verifier.OutsideRationalVerifierProfile):
            verifier.bound_stored_control(empty_moments(9,coordinate_contract='too-wide'),[[F(0) for j in range(9)]for i in range(9)])
        METRICS['rejections']={'explicit_float_conversion_preserved':True,'negative_controls':6}

if __name__=='__main__':
    destination=ROOT/'POST_INDEPENDENT_RECEIPT.attempt1.json'
    if destination.exists():raise SystemExit('refusing overwrite')
    before=pins();started=time.perf_counter();stream=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(PostOracles)
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    after=pins();seconds=time.perf_counter()-started
    receipt={'kind':'independent_exact_series_oracle_for_rational_post_verifier','source_pins_before':before,'source_pins_after':after,'source_bytes_unchanged':before==after,'python':sys.version,'platform':platform.platform(),'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'wall_seconds':seconds,'metrics':METRICS,'output':stream.getvalue(),'all_bound_comparisons_use_Fraction':True,'float_log_used_only_to_propose_candidate':True,'oracle_log_and_exp_intervals_use_rational_series':True,'model_data_used':False,'hia_native_execution':False}
    destination.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print(stream.getvalue(),end='')
    print(json.dumps({'receipt':str(destination),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'seconds':seconds,'source_bytes_unchanged':before==after}))
    raise SystemExit(0 if result.wasSuccessful() and before==after else 1)
