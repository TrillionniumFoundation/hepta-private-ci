"""Verify aggregate consistency and public-file integrity; no model execution."""
import hashlib,json,math
from pathlib import Path
R=Path(__file__).resolve().parent
SHA=lambda b:hashlib.sha256(b).hexdigest()
def read(name):return json.loads((R/name).read_bytes())
def close(a,b):assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),(a,b)
def counts(model):
    n=model['valid_labels'];conf=model['confusion_true_rows_predicted_columns']
    assert len(conf)==7 and all(len(row)==7 for row in conf)
    assert sum(map(sum,conf))==n
    assert sum(conf[i][i]for i in range(7))==model['hits']
    assert [sum(row)for row in conf]==model['true_counts']
    assert [sum(conf[i][j]for i in range(7))for j in range(7)]==model['prediction_counts_valid']
    assert model['input_rows']==n+model['missing_labels']
    daily=model['daily'];assert sum(d['n']for d in daily)==n
    assert sum(d['hits']for d in daily)==model['hits']
    close(sum(d['nll_sum']for d in daily)/n,model['nll_row'])
    close(sum(d['nll_mean']for d in daily)/len(daily),model['nll_day'])
def main():
    names=(R/'PUBLISH_FILES.txt').read_text().splitlines();assert len(names)==len(set(names))==28
    manifest=read('manifest.json')
    assert set(manifest['files'])==set(names)-{'manifest.json','verification.json'}
    for name,info in manifest['files'].items():
        raw=(R/name).read_bytes();assert len(raw)==info['bytes']and SHA(raw)==info['sha256'],name
    q,d,c,l,f,a=[read(n)for n in ['result.json','derived_result.json','ce_result.json','price_lora_result.json','fresh32_result.json','archive_audit.json']]
    assert all(x['complete']for x in [q,d,c,l,f])
    assert q['selection_frozen_before_F']and c['selection_frozen_before_F']and l['selection_frozen_before_F']
    assert d['no_new_F_selection']and d['C_selected_unchanged']==q['C_selected']
    assert d['main_source_sha256']==SHA((R/'run.py').read_bytes())
    assert d['main_result_sha256']==SHA((R/'result.json').read_bytes())
    assert c['reader_sha256']==l['reader_sha256']==d['main_source_sha256']
    source=q['adapter_sha256'];assert source==c['adapter_sha256']==l['adapter_sha256']==f['adapter_sha256']
    base=dict(id='original',C=q['baseline']['C'],radius=0,margin=0)
    chosen=min([base]+q['candidates'],key=lambda x:(x['C']['nll_day'],x['radius'],x['margin']))['id']
    assert chosen==q['C_selected']=='m4_r128'
    base=dict(id='original',C=c['baseline']['C'],radius=0,steps=0)
    assert min([base]+c['candidates'],key=lambda x:(x['C']['nll_day'],x['radius'],x['steps']))['id']==c['C_selected']
    base=dict(id='original',C=l['baseline']['C'],effective_product_change_norm=0,steps=0,lr=0,regularization=0)
    assert min([base]+[v for v in l['candidates']if v['admissible']],
        key=lambda v:(v['C']['nll_day'],v['effective_product_change_norm'],v['steps'],v['lr'],-v['regularization']))['id']==l['C_selected']
    for record in q['candidates']:
        v=d['direct'][record['id']]
        assert v['main_candidate_sha_match']and v['radius_pass']
        assert v['identity']['sha256']==record['candidate_sha256']
        assert v['identity']['effective_delta_norm']<=record['radius']
        assert record['restored_sha256']==source
    for records in [d['pgd4096'],d['converged_normal_equations']]:
        for v in records.values():
            assert v['radius_pass']and v['identity']['effective_delta_norm']<=v['radius']
    for v in d['converged_normal_equations'].values():
        assert v['info']==0 and v['kkt_relative']<=d['cg_protocol']['KKT_relative_limit']
        assert v['F32_argmax_disagreements']==0
    for v in c['candidates']:
        assert v['effective_norm']<=v['radius']and v['restored_sha256']==source
        assert v['convex_gap']<=1e-7 and v['steps']<300
    assert l['trainable_parameters']==2313 and len(l['candidates'])==18
    assert all(v['restored_sha256']==source for v in l['candidates'])
    assert max(v['absolute_error']for v in l['finite_difference'])<1e-7
    for models in d['models'].values():
        for model in models.values():counts(model)
    for model in f['CE_descriptor']['models'].values():counts(model)
    assert d['jeffreys_prior']['alpha']==.5
    assert d['jeffreys_prior']['B_counts']==[0,17,52,79,35,17,0]
    for phase in ['C','F']:
        prior=d['models']['jeffreys_prior'][phase]
        assert prior['nll_day']<d['models']['direct_m4_r128'][phase]['nll_day']
        selected_ce=next(v for v in c['candidates']if v['id']==c['C_selected'])
        ce=selected_ce['C']if phase=='C'else c['test'][c['C_selected']]
        lo=next(v for v in l['candidates']if v['id']==l['C_selected'])['C']if phase=='C'else l['test'][l['C_selected']]
        assert prior['nll_day']<ce['nll_day']and prior['nll_day']<lo['nll_day']
        assert prior['hits']>=ce['hits']and prior['hits']>=lo['hits']
    assert f['rows']==32 and f['native_frontend_implemented']is False
    assert f['encoder_rerun_in_this_supplement']is False
    for v in f['candidates'].values():
        assert v['native_existing_guard_accepted']and v['native_exit_code']==0
        assert v['argmax_disagreements']==0 and v['rows_with_margin_greater_than_2_centered_error']==32
        assert v['raw_max_abs']>1e-4
    physical=read('price_lora_physical_result.json');physical_protocol=read('price_lora_physical_protocol.json')
    winner=next(v for v in l['candidates']if v['id']==l['C_selected'])
    assert physical['candidate_sha256']==physical_protocol['candidate_sha256']==winner['candidate_sha256']
    assert physical['complete']and physical['rows']==32 and physical['new_F_selection']is False
    assert physical['source_adapter_sha256']==source and physical['base_sha256']==q['base_sha256']
    for key in ['selection_sha256','fresh_z_sha256','native_binary_sha256']:
        assert physical[key]==physical_protocol[key]
    assert physical['actual_pinned_PyTorch_class']and physical['encoder_rerun']is False
    assert physical['ACT_output_recomputed']is False
    for key in ['ACT_parameter_bytes_unchanged','all_nonprice_bytes_unchanged',
                'baseline_pre_GELU_H_logits_exact_fresh_cache','unchanged_764_pre_and_GELU_channels_exact',
                'in_memory_factor_restore_exact','full_price_scorer_restore_exact',
                'isolated_byte_rollback_exact','source_files_unchanged']:
        assert physical[key],key
    assert physical['changed_F32_values_by_factor']=={'A1':1536,'B1':8,'A3':676,'B3':1}
    assert physical['trainable_parameter_count']==2313
    assert physical['first4_GELU_changed_count_by_channel']==[224]*4
    assert physical['output_B3_changed']and physical['output_B3_nonzero']
    assert physical['native_exit_code']==0 and physical['native_existing_guard_accepted']
    comparison=physical['native_comparison']
    assert comparison['argmax_disagreements']==0 and comparison['rows_with_margin_greater_than_2_centered_error']==32
    assert comparison['raw_max_abs']>1e-4
    assert {k:v['argmax_disagreements']for k,v in physical['factor_restore_interventions'].items()}=={'A1':30,'B1':32,'A3':32,'B3':32}
    scope=a['used_partitions'];inv=a['later_file_inventory']
    assert scope==read('archive_range.json')and inv==read('archive_inventory.json')
    assert scope['partitions']['F']['input_last']=='2026-12-11'
    assert scope['shared_C_F_input_dates']==['2026-11-19']
    assert scope['partitions']['F']['assigned_dates_without_valid_input']==['2026-11-26']
    assert scope['F_later']['first_date']=='2026-11-20'and scope['F_later']['valid_labels']==424
    assert scope['partitions']['F']['last_input']['actual_observed_settlement_quote_utc']is None
    assert inv['quote_or_label_contents_read']is False and inv['complete_later_filename_coverage']==[]
    for record in [d,c,l]:assert record.get('source_adapter_unchanged',record.get('source_unchanged',False))
    assert f['source_files_unchanged']
    out=dict(schema='hepta.wsp.fullridge-public-verification.v1',verified=True,
        manifest_sha256=SHA((R/'manifest.json').read_bytes()),public_files=28,
        checks=['file hashes and sizes','frozen C choices','fixed prior control','confusion and daily sums',
            'actual F32 norms','converged normal-equation residuals','CE convex gaps',
            'all price-LoRA controls','fresh32 source scope and observed decision margins',
            'fixed full-price-scorer parity, factor wiring and rollback','archive date scope'],
        interpretation='Aggregate and artifact consistency only; no model replay, new market evidence, or directed-rounding proof.',
        SVD_lower_bound_scope='retained-rank model; full-matrix finite-radius extension requires truncation-error control')
    (R/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()

