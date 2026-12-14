"""Independent audit of the frozen public aggregate ALTER checkpoint result.

This does not rerun private forwards or select with F. It reconstructs selection
using B/C records before reading the already selected F summaries. Numerical
proxy checks are diagnostics on published values, not interval certificates.
"""
import argparse
import hashlib
import json
from pathlib import Path


PIN = '6f96feb2f3f83798b5a4f6e25da93bbf7e7623b4acdd7126b2405d7f411a1f03'


def simple(q):
    return {k:q[k] for k in ('n', 'hits', 'nll_day', 'nll_row', 'brier')}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('result',type=Path)
    args=parser.parse_args()
    raw=args.result.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==PIN
    result=json.loads(raw)
    assert result['complete'] and result['source_unchanged'] and result['new_unchanged']
    assert result['F_is_reused_history'] and not result['production_eligible']
    assert result['selection_frozen_before_F']
    records=result['candidates']
    assert len(records)==72 and len({r['id'] for r in records})==72
    byid={r['id']:r for r in records}
    assert result['guard_rows']==8 and result['new_rows']==192 and result['options']==7
    assert result['group_row_weight_ratio_at_s1']==24
    methods=tuple(result['methods'])
    families=methods+('conditional_rank_first','conditional_new_first')
    assert all(sum(r['family']==f for r in records)==15 for f in methods)
    assert all(sum(r['family']==f for r in records)==5 for f in families[-2:])
    assert all(r['restored_sha256']==result['source_sha256'] for r in records)
    assert all(r['admissible'] for r in records)
    # The same declared selection rule, independently evaluated on B/C fields.
    selected={}
    for family in ('all',)+families:
        pool=[r for r in records if family=='all' or r['family'] in ('control',family)]
        selected[family]={}
        for key,protect in [('C',False),('C_guard_preserving',True)]:
            eligible=[r for r in pool if r['admissible'] and (not protect or r['guard_correct']==8)]
            ordered=sorted(eligible,key=lambda r:(r['C']['nll_day'],r['old_displacement'],r['id']))
            selected[family][key]=ordered[0]['id']
    assert selected==result['selections']
    # The final result contains all fields of the selection snapshot. Recreate
    # its original sorted-key serialization without post-selection additions.
    frozen=dict(result)
    for key in ('selection_sha256','test','fixed_B_prior','source_unchanged','new_unchanged',
                'seconds','peak_rss_bytes','limitation'):
        frozen.pop(key)
    frozen['complete']=False
    selection_sha=hashlib.sha256(json.dumps(frozen,sort_keys=True,allow_nan=False).encode()).hexdigest()
    assert selection_sha==result['selection_sha256']
    max_kl_ratio=0.
    for record in records:
        for group in ('new','guard'):
            item=record['physical_teacher_response'][group]
            assert item['option_mse']>=0 and item['teacher_KL']>=-1e-10
            assert abs(item['teacher_KL_upper']-7*item['option_mse']/4)<1e-12
            assert abs(item['hard_label_CE_change_upper']**2-14*item['option_mse'])<1e-9*(1+item['option_mse'])
            assert item['teacher_KL']<=item['teacher_KL_upper']+1e-10*(1+item['teacher_KL_upper'])
            if item['teacher_KL_upper']:
                max_kl_ratio=max(max_kl_ratio,item['teacher_KL']/item['teacher_KL_upper'])
    rank_gaps=[]
    max_floor_error=0.
    max_scalar_difference=0.
    for layer in result['layer_solutions']:
        assert abs(layer['mu']-.001*layer['guard_trace']/768)<1e-15
        assert layer['mu']>0
        m=layer['methods']
        free=m['old_free_rank']['common_old_target']['total']
        fixed=m['old_fixed_B']['common_old_target']['total']
        naive=m['old_naive_svd']['common_old_target']['total']
        max_floor_error=max(max_floor_error,abs(free-layer['rank_floor']))
        tolerance=1e-8*(1+abs(free))
        assert abs(free-layer['rank_floor'])<tolerance
        assert free<=fixed+tolerance and free<=naive+tolerance
        if layer['layer']==1:
            rank_gaps.append(dict(strength=layer['strength'],fixed_minus_free=fixed-free,
                                  naive_minus_free=naive-free,rank_tail=layer['tail_energy']))
        else:
            max_scalar_difference=max(max_scalar_difference,layer['scalar_fixed_free_row_max_abs'])
    conditionals=[r for r in records if 'conditional' in r]
    max_machine_proxy_mse_difference=0.
    max_quantization_identity_difference=0.
    for record in conditionals:
        c=record['conditional'];s=record['strength']
        for key in ('continuous','decoded_factor_real_proxy'):
            v=c[key]
            assert abs(v['total']-v['new']-s*v['guard']-c['mu']*v['displacement'])<1e-10*(1+v['total'])
        identity=abs(c['parameter_quantization_real_proxy_gap']-c['expected_rounding_gap']-c['residual_cross_term'])
        assert identity<1e-9*(1+c['continuous']['total'])
        max_quantization_identity_difference=max(max_quantization_identity_difference,identity)
        for group in ('new','guard'):
            gap=abs(c['decoded_factor_real_proxy'][group]-record['physical_teacher_response'][group]['option_mse'])
            max_machine_proxy_mse_difference=max(max_machine_proxy_mse_difference,gap)
    common=[r for r in records if r['family'] in methods]
    best_common=min(common,key=lambda r:r['C']['nll_day'])
    assert all(r['C']['nll_day']>byid['new']['C']['nll_day'] for r in common)
    # Only now use the already-frozen selected F readouts for description.
    ids=['original','new',selected['all']['C'],selected['all']['C_guard_preserving']]
    summary=[]
    for name in ids:
        record=byid[name]
        test=result['test'][name]
        assert test['domain_valid'] and not test['used_for_selection']
        summary.append(dict(id=name,candidate_sha256=record['candidate_sha256'],
                            B_guard_hits=record['guard_correct'],B=simple(record['B']),
                            C=simple(record['C']),F=simple(test['F'])))
    output=dict(schema='hepta.wsp.alter-aggregate-independent-review.v1',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                audited_result_sha256=PIN,selection_sha256=selection_sha,
                scope='Public raw-scorer aggregate consistency; not an independent rerun of private logits or matrices, and not the full deployed post-calibrated pipeline.',
                reported_output_scope='Raw price scorer before deployed posterior calibration.',
                deployed_post_calibrator_evaluated=False,
                candidates=len(records),B_C_selection_reconstructions=14,
                physical_teacher_KL_formula_checks=144,
                selection_snapshot_serialization_reproduced=True,
                all_candidate_source_restore_hashes_match=True,
                maximum_teacher_KL_to_bound_ratio=max_kl_ratio,
                maximum_rank_floor_float_discrepancy=max_floor_error,
                maximum_scalar_fixed_free_row_difference=max_scalar_difference,
                first_layer_subspace_proxy_gaps=rank_gaps,
                best_of_60_common_proxy_arms=dict(id=best_common['id'],C=simple(best_common['C'])),
                all_60_common_proxy_arms_have_worse_C_NLL_than_new=True,
                max_conditional_normal_residual_estimate=max(r['conditional']['normal_residual_estimate'] for r in conditionals),
                max_conditional_parameter_quantization_proxy_gap=max(r['conditional']['parameter_quantization_real_proxy_gap'] for r in conditionals),
                max_quantization_identity_difference=max_quantization_identity_difference,
                max_machine_vs_real_proxy_MSE_difference=max_machine_proxy_mse_difference,
                MSE_difference_is_not_a_pointwise_machine_logit_error_bound=True,
                selected_readouts=summary,
                fixed_B_prior={k:simple(result['fixed_B_prior'][k]) for k in ('B','C','F')},
                conclusions=['The rank-constrained quadratic was solved to numerical consistency; all common-proxy edits still lose on C.',
                    'The conditional final edit changes actual inputs, targets, centering, and ridge together; this does not isolate the causal contribution of centering.',
                    'The C-selected edit does not improve the reported historical F NLL or hits over the trained target; the fixed prior remains better.',
                    'Protecting the selected eight B rows does not certify population performance.',
                    'No fresh holdout, trading benefit, or universal impossibility theorem follows from these aggregate results.'])
    path=Path(__file__).with_suffix('.json')
    path.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(path),selection_sha256=selection_sha,
                          selections=selected['all'],best_common_C=best_common['C']['nll_day']),allow_nan=False))


if __name__=='__main__':
    main()
