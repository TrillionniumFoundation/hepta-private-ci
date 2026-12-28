"""Aggregate/provenance verification; does not execute a model or relabel data."""
import hashlib,json,math
from pathlib import Path
R=Path(__file__).resolve().parent
SHA=lambda b:hashlib.sha256(b).hexdigest()
def read(n):return json.loads((R/n).read_bytes())
def main():
    names=(R/'PUBLISH_FILES.txt').read_text().splitlines();assert len(names)==len(set(names))==11
    manifest=read('manifest.json');assert set(manifest['files'])==set(names)-{'manifest.json','verification.json'}
    for n,v in manifest['files'].items():
        b=(R/n).read_bytes();assert len(b)==v['bytes']and SHA(b)==v['sha256'],n
    q=read('result.json');a=read('audit.json');p=read('protocol.json');u=read('unit_result.json')
    assert q['complete']and a['complete']and u['complete']
    assert q['candidate_metadata_sha256']==p['metadata_sha256']==a['artifact']['candidate_metadata_sha256']
    assert q['source_adapter_sha256']==p['original_adapter_sha256']==a['artifact']['adapter_sha256']
    assert q['fixed_fullprice_sha256']==p['fixed_fullprice_sha256']
    assert q['original_artifact_calibration_binding_valid']and not q['fixed_fullprice_calibration_binding_valid']
    assert q['refit_performed']is False and q['new_F_selection']is False and q['production_eligible']is False
    assert q['rows']==935 and q['baseline_cached_argmax_disagreements']==0 and q['baseline_cached_max_abs']<5e-5
    assert q['original_dataset_label_replay_matches']and q['original_training_raw_mean_replay_exact']and q['original_raw_receipt_digest_matches']
    assert q['original_training_rows']==32 and q['original_training_class_counts']==[0,5,8,9,5,4,1]
    assert q['training_dataset_sha256']==p['training_dataset_sha256']==a['training']['original_dataset_sha256']
    assert all(v['job_keys']==v['matching']and len(v['matching'])==1 for v in q['recorded_runtime_source_matches'].values())
    assert q['full935_encoder_fresh']is False and q['prior_raw_chain_rows']==32
    for models in q['models'].values():
        for phase,v in models.items():
            n=208 if phase=='C' else 426;assert v['valid_labels']==n
            conf=v['confusion_true_rows_predicted_columns'];assert sum(map(sum,conf))==n
            assert sum(conf[i][i]for i in range(7))==v['hits']
            assert [sum(conf[i][j]for i in range(7))for j in range(7)]==v['prediction_counts_valid']
            assert sum(d['n']for d in v['daily'])==n and sum(d['hits']for d in v['daily'])==v['hits']
            assert math.isclose(sum(d['nll_mean']for d in v['daily'])/len(v['daily']),v['nll_day'],abs_tol=1e-12)
    assert q['models']['original_raw']['F']['hits']==17
    for name in ['original_frozen_v8','fixed_fullprice_frozen_v8']:
        assert q['models'][name]['F']['hits']==228 and q['models'][name]['F']['prediction_counts_valid']==[0,0,0,426,0,0,0]
    for phase in ['C','F']:
        prior=q['models']['fixed_B_Jeffreys_prior'][phase]['nll_day']
        assert prior<q['models']['original_frozen_v8'][phase]['nll_day']
    assert u['synthetic_only']and u['probes']==13 and u['all_original_vs_offline_operational_labels_equal']
    assert u['representative_classes']==list(range(7))and u['boundary_disagreements']==4
    assert a['training']['price_unique_rows']==32 and a['training']['price_presentations']==128
    assert a['current_state']['job_counts']['RUNNING']==0 and not a['current_state']['completed_jobs_are_cumulative_updates']
    assert a['replay_receipt']['exit_code']==0 and a['replay_receipt']['output_complete']and a['replay_receipt']['output_durable']
    out=dict(schema='hepta.wsp.original-price-contract-verification.v1',verified=True,public_files=11,
             manifest_sha256=SHA((R/'manifest.json').read_bytes()),
             scope='Published aggregate consistency and identity checks; not a new model replay or market experiment.')
    (R/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
