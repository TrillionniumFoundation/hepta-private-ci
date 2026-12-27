"""Post hoc saved-table study and independent numerical invariants.

The fixed inputs are the already exposed B2 development action values.
No new model is trained, selected, or deployed by this study.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json, math, struct, traceback
from solve import solve

ROOT = Path(__file__).resolve().parent


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    records, checks = [], []
    def check(name, value):
        checks.append({'name': name, 'passed': bool(value)})
        if not value: raise AssertionError(name)
    def accepted(name, result):
        records.append({'name': name, 'result': result})
        check(name+'/normalized', all(abs(math.fsum(row)-1) <= 2e-15 for row in result['probabilities']))
        check(name+'/feasible_KL', result['actual_KL'] <= result['KL_budget']+5e-12)
        check(name+'/monotonic_value', result['gain'] >= -5e-13)
        if result['primal_dual_gap'] is not None:
            check(name+'/primal_dual', abs(result['primal_dual_gap']) <= 5e-12)
            check(name+'/stationarity', result['max_stationarity_residual'] <= 5e-12)
        return result
    report = {'schema': 'ndu.global-policy-KL.saved-table-diagnostic.v1', 'passed': False,
        'post_hoc_development_diagnostic': True, 'new_training_inference_or_population_claim': False,
        'old_frozen_B2_or_N7_changed': False, 'new_model_target_codec_native_calls': 0,
        'numeric_tolerances_only_for_this_new_solver': {'KL': 5e-12, 'primal_dual': 5e-12, 'stationarity': 5e-12},
        'checks': checks, 'records': records, 'error': None}
    try:
        raw = (ROOT.parent/'root_modal4_B_actual_v2r2/RESULT.original.json').read_bytes()
        check('actual_B2_result_identity', pin(raw) == {'bytes': 1311551, 'sha256': '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'})
        report['actual_B2_public_result'] = pin(raw)
        s = json.loads(raw)['study']; rows = s['shared']['local_objectives']
        def array(x):
            b=bytes.fromhex(x['data_hex']);check('array/'+x['sha256'],pin(b)=={'bytes':x['bytes'],'sha256':x['sha256']})
            return list(struct.unpack('<'+'d'*(len(b)//8),b))
        q = [array(x['action_values']) for x in rows]
        reference = [[math.exp(x) for x in array(row['routing_log_words'])] for row in rows]
        fees = [float(F(int(row['fees']['critic']['numerator']),int(row['fees']['critic']['denominator']))) for row in rows]
        report['input'] = {'saved_q_words': q, 'reference_exp_saved_log_words_before_normalization': reference,
                           'fees_F64': fees, 'weights': [0.5,0.5], 'eta': 4.0,
                           'original_raw_log_NDU': s['shared']['global_objectives']['recursive_NDU']}
        for budget in (0.0,0.01,0.05,0.2,0.8,2.0):
            accepted('B2_shared_budget_'+str(budget),solve(q,reference,[0.5,0.5],fees,4.0,budget))
        check('budget_values_nondecreasing',all(a['result']['objective'] <= b['result']['objective']+1e-13 for a,b in zip(records[:5],records[1:6])))
        last=records[5]['result'];check('fixed_table_optimum_Stop',last['probabilities']==[[1.,0.,0.,0.,0.]]*2)
        check('action_set_gap_not_removed',last['objective'] < s['selection']['menu'][26]['NDU'])
        toy=accepted('independent_binary_KL',solve([[0.,1.]],[[.5,.5]],[1.],[0.],1.,.1))
        # The binary objective is strictly increasing in action-1 probability.
        # Find the maximal feasible grid point directly, without the dual solver.
        best=0.5
        for integer in range(50000,100001):
            p=integer/100000
            kl=(0. if p==1 else (1-p)*math.log(2*(1-p)))+p*math.log(2*p)
            if kl <= .1: best=p
        check('binary_independent_grid_bound',best-2e-13 <= toy['probabilities'][0][1] <= best+1e-5+2e-13)
        tie=accepted('ties_condition_reference',solve([[1.,1.,0.]],[[.2,.3,.5]],[1.],[0.],4.,2.))
        check('ties_preserve_reference_ratio',all(abs(x-y)<2e-15 for x,y in zip(tie['probabilities'][0],[.4,.6,0.])))
        constant=accepted('constant_values',solve([[2.,2.]],[[.2,.8]],[1.],[.1],4.,.5))
        check('constant_returns_reference',constant['status']=='reference' and constant['probabilities']==constant['reference_normalized'])
        shifted=accepted('common_fee_translation',solve(q,reference,[.5,.5],[x+.25 for x in fees],4.,.2))
        original=records[3]['result']
        check('translation_policy_invariant',max(abs(x-y) for a,b in zip(original['probabilities'],shifted['probabilities']) for x,y in zip(a,b)) < 5e-13)
        check('translation_value_equivariant',abs(original['objective']-.25-shifted['objective'])<5e-13)
        accepted('unequal_context_weights',solve(q,reference,[.2,.8],fees,4.,.2))
        report['passed']=True
    except BaseException as error:
        report['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    report['source']={n:pin((ROOT/n).read_bytes()) for n in ('THEORY_ZH.md','solve.py','run_diagnostics.py')}
    report['checks_passed']=sum(c['passed'] for c in checks)
    with (ROOT/'DIAGNOSTICS.json').open('x') as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({'passed':report['passed'],'checks':len(checks),'records':len(records),'error':report['error']}))
    return 0 if report['passed'] else 1


if __name__=='__main__': raise SystemExit(main())
