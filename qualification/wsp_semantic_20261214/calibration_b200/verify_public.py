"""Public aggregate/identity checks only; does not execute checkpoint inference."""
import hashlib,json,math
from pathlib import Path
R=Path(__file__).resolve().parent
SHA=lambda b:hashlib.sha256(b).hexdigest()
def read(n):return json.loads((R/n).read_bytes())
def near(a,b,tol=1e-12):assert math.isclose(a,b,rel_tol=tol,abs_tol=tol),(a,b)
def main():
    names=(R/'PUBLISH_FILES.txt').read_text().splitlines();assert len(names)==len(set(names))==11
    m=read('manifest.json');assert set(m['files'])==set(names)-{'manifest.json','verification.json'}
    for name,v in m['files'].items():
        raw=(R/name).read_bytes();assert SHA(raw)==v['sha256']and len(raw)==v['bytes'],name
    q,p,x=[read(n)for n in ['result.json','protocol.json','execution_receipt.json']]
    assert q['complete']and q['rows']==935 and q['B_rows']==200
    assert q['adapter_sha256']==p['fixed_adapters']
    assert q['original_production_refit_exact']and q['original_32_apply_exact']
    assert q['original_training_rows']==32 and q['production_population_limits_unchanged']==[16,32]
    assert q['original_32_numerical_fields_exact']==['real_target_class_counts','train_prior_probs','mean_training_raw_probs','model_weight','model_weight_max','quadratic_numerator','quadratic_denominator']
    assert q['profiles_frozen_before_C_F_evaluation']and q['previous_failed_report_profiles_exact']
    assert q['fixed_models_no_new_selection']and q['C_F_is_reused_history']
    for k in ['C_F_used_for_fit','neural_training_performed','production_profile_modified','production_eligible','full935_encoder_fresh']:
        assert q[k]is False,k
    assert q['source_files_unchanged']and q['in_memory_original_scorer_restore_exact']
    assert q['B_counts']==[0,17,52,79,35,17,0]and q['B_date_range']==['2026-11-05','2026-11-09']
    assert q['B_profile_schema']=='hepta.wsp.research-only.B200-centered-brier.v1'
    assert q['research_profiles_file_sha256']=='1769e298a54f23cd56afcf438e1e7902554a75057c3fe5bee2d4e5359f48ee8f'
    assert q['baseline_cached_argmax_disagreements']==0 and q['baseline_cached_max_abs']<5e-5
    assert len(q['models'])==15
    for model in q['models'].values():
        for phase,v in model.items():
            n=208 if phase=='C'else 426;assert v['valid_labels']==n
            assert v['input_rows']==n+v['missing_labels']
            conf=v['confusion_true_rows_predicted_columns'];assert sum(map(sum,conf))==n
            assert sum(conf[i][i]for i in range(7))==v['hits']
            assert [sum(row)for row in conf]==v['true_counts']
            assert [sum(conf[i][j]for i in range(7))for j in range(7)]==v['prediction_counts_valid']
            assert v['nll_infinite_count']==0
            daily=v['daily'];assert sum(a['n']for a in daily)==n and sum(a['hits']for a in daily)==v['hits']
            assert len(daily)==(8 if phase=='C'else 16)
            near(sum(a['nll_sum']for a in daily)/n,v['nll_row'])
            near(sum(a['nll_mean']for a in daily)/len(daily),v['nll_day'])
            near(sum(a['n']*a['brier_mean']for a in daily)/n,v['brier'])
    assert q['models']['original_B200_calibrated']==q['models']['B_Laplace1_prior']
    for name,v in q['calibration_statistics'].items():
        lam=v['model_weight'];a=v['quadratic_numerator'];d=v['quadratic_denominator'];maximum=v['model_weight_max']
        assert 0<=lam<=maximum<=1 and d>=0
        assert lam==(min(maximum,max(0.,a/d))if d>0 else 0.)
        assert v['KKT_violation']==0 and v['B_brier_calibrated']<=v['B_brier_prior']+1e-12
        near(v['B_brier_prior']-2*lam*a/200+lam*lam*d/200,v['B_brier_calibrated'])
        assert v['B_calibrated_mean_max_abs_from_prior']<2e-15
        assert v['old_profile_adapter_binding_valid']==(name=='original')
        if name=='original':assert lam==0 and a<0 and v['active_bound']=='lower'
        else:assert lam==maximum and v['active_bound']=='upper'
        for phase in ['C','F']:
            for field,ref in [('versus_B_Laplace1','B_Laplace1_prior'),('versus_old_frozen',name+'_old_frozen')]:
                pairs=q['paired_daily_differences'][name][phase][field]
                newer=q['models'][name+'_B200_calibrated'][phase]['daily'];older=q['models'][ref][phase]['daily']
                for diff,first,second in zip(pairs,newer,older,strict=True):
                    assert diff['date']==first['date']==second['date']and diff['n']==first['n']==second['n']
                    near(diff['nll_delta'],first['nll_mean']-second['nll_mean'])
                    near(diff['brier_delta'],first['brier_mean']-second['brier_mean'])
                    assert diff['hit_delta']==first['hits']-second['hits']
    for name in q['adapter_sha256']:
        new=q['models'][name+'_B200_calibrated']['F'];prior=q['models']['B_Jeffreys05_prior']['F']
        assert new['nll_day']>prior['nll_day']and new['brier']>prior['brier']
    assert x['successful']['source_sha256']==SHA((R/'run.py').read_bytes())
    assert x['successful']['protocol_sha256']==SHA((R/'protocol.json').read_bytes())
    assert x['successful']['result_sha256']==SHA((R/'result.json').read_bytes())
    status=x['successful']['terminal'];assert status['state']=='succeeded'and status['exit_code']==0
    assert status['output_complete']and status['output_durable']and status['terminal_publication_confirmed']
    fail=read('failed_attempt.json');reportfail=read('failed_report_attempt.json')
    assert fail['exit_code']==1 and not fail['B200_fit_performed']and not fail['C_F_metrics_evaluated']
    assert reportfail['status']['exit_code']==1 and reportfail['B200_fit_completed']and reportfail['profiles_frozen_before_CF']
    assert reportfail['frozen_profile_sha256']==q['research_profiles_file_sha256']
    out=dict(schema='hepta.wsp.B200-calibration-public-verification.v1',verified=True,public_files=11,
        manifest_sha256=SHA((R/'manifest.json').read_bytes()),
        scope='Hashes, frozen model/population bindings, formula identities, daily/confusion aggregates and terminal receipts only; not a new model run or independent future test.')
    (R/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
