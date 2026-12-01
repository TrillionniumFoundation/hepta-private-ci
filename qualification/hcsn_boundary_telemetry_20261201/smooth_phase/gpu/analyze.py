"""Independent artifact and arithmetic checks; never selects a model or retrains."""
import base64
import hashlib
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
ARMS=('circle_native','circle_plain','circle_plain_rate','hard_phase','tanh_rnn','lif_surrogate')
SEEDS=(64003,64019,64037)


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def stats(values):
    a=np.asarray(values,dtype=float)
    return dict(n=len(a),mean=float(a.mean()),sample_sd=float(a.std(ddof=1)) if len(a)>1 else None,
                minimum=float(a.min()),maximum=float(a.max()))


def analyze():
    result=json.loads((HERE/'result.json').read_text())
    manifest=json.loads((HERE/'build_manifest.json').read_text())
    data=np.load(HERE/'fixture.npz',allow_pickle=False)
    predictions=np.load(HERE/'predictions.npz',allow_pickle=False)
    checks={}
    checks['actual_cuda']=result['device']=='cuda' and 'T4' in result['accelerator'] and result['device_matrix_product']==10416
    checks['source_digest']=result['source_sha256']==manifest['benchmark_sha256']
    checks['fixture_digest']=hashlib.sha256((HERE/'fixture.npz').read_bytes()).hexdigest()==result['fixture_sha256']==manifest['fixture_sha256']
    checks['prediction_digest']=hashlib.sha256((HERE/'predictions.npz').read_bytes()).hexdigest()==result['prediction_archive_sha256']
    checks['all_input_arrays']=all(digest(data[k])==v['sha256'] for k,v in manifest['arrays'].items())
    checks['all_18_rows_complete']=len(result['rows'])==18 and result['all_arms_completed'] and not result['failures']
    checks['training_count']=all(row['completed_updates']==128 and row['parameter_count']==1138 for row in result['rows'])
    checks['unique_rows']=set((r['seed'],r['arm']) for r in result['rows'])=={(s,a) for s in SEEDS for a in ARMS}
    fit=data['train_raw'][data['fit_index']].reshape(-1,8,2).astype(float)
    checks['normalization_uses_fit_only']=np.array_equal(fit.mean((0,1)),data['mean']) and np.array_equal(fit.std((0,1)),data['std'])
    checks['fit_validation_disjoint']=not set(data['fit_index']).intersection(data['val_index'])
    checks['fit_validation_partition']=set(data['fit_index']).union(data['val_index'])==set(range(7494))
    checks['same_batches_within_seed']=all(len({r['batch_indices_sha256'] for r in result['rows'] if r['seed']==seed})==1 for seed in SEEDS)
    checks['same_initial_parameters_within_seed']=all(len({tuple((k,v['sha256']) for k,v in r['checkpoints'][0]['parameter_state'].items()) for r in result['rows'] if r['seed']==seed})==1 for seed in SEEDS)
    train_y=data['train_label'];val_y=train_y[data['val_index']];test_y=data['test_label']
    snapshots=0;max_ce_error=0.;numerical=[];table=[];by_key={}
    for row in result['rows']:
        seed,arm=row['seed'],row['arm'];by_key[seed,arm]=row
        for cp in row['checkpoints']:
            size=0
            for p in cp['parameter_state'].values():
                raw=base64.b64decode(p['data_base64'],validate=True)
                assert hashlib.sha256(raw).hexdigest()==p['sha256']
                a=np.frombuffer(raw,dtype='<f4').reshape(p['shape'])
                assert np.isfinite(a).all()
                size+=a.size
            assert size==1138;snapshots+=1
            val=predictions[f'{seed}_{arm}_{cp["update"]}_validation_pred']
            assert val.shape==(750,) and int((val==val_y).sum())==cp['validation']['correct']
            if 'official_test' in cp:
                z=predictions[f'{seed}_{arm}_{cp["update"]}_test_logits']
                assert z.shape==(3498,10) and np.isfinite(z).all()
                assert digest(z)==cp['official_test']['logits_sha256']
                assert int((z.argmax(1)==test_y).sum())==cp['official_test']['correct']
                ce=float(np.mean(np.logaddexp.reduce(z.astype(float),axis=1)-z[np.arange(len(z)),test_y]))
                max_ce_error=max(max_ce_error,abs(ce-cp['official_test']['cross_entropy']))
        final=row['checkpoints'][-1]
        table.append(dict(seed=seed,arm=arm,test64=next(c['official_test']['accuracy'] for c in row['checkpoints'] if c['update']==64),
                          test128=final['official_test']['accuracy'],validation128=final['validation']['accuracy'],
                          fit_seconds=row['fit_including_evaluations_seconds'],update_seconds=row['update_wall_seconds'],
                          whole_seconds=row['whole_model_seconds'],time_to_validation_quality=row['time_to_validation_quality'],
                          verification_seconds=(row['final_half_step_verification'] or {}).get('seconds',0.)))
        if arm.startswith('circle_'):
            verify=row['final_half_step_verification']
            assert verify['same_final_weights']
            for name,y in [('validation',val_y),('test',test_y)]:
                z=predictions[f'{seed}_{arm}_final_h2_{name}_logits']
                assert digest(z)==verify[name]['refined']['logits_sha256']
                assert int((z.argmax(1)==y).sum())==verify[name]['refined']['correct']
            coarse=predictions[f'{seed}_{arm}_128_test_logits']
            refined=predictions[f'{seed}_{arm}_final_h2_test_logits']
            assert int((coarse.argmax(1)!=refined.argmax(1)).sum())==verify['test']['prediction_disagreements']
            numerical.append(dict(seed=seed,arm=arm,**verify))
    checks['parameter_snapshots_verified']=snapshots==108
    checks['cross_entropy_independent_max_error']=max_ce_error
    checks['cross_entropy_arithmetic']=max_ce_error<2e-5
    summaries={}
    for arm in ARMS:
        rows=[r for r in table if r['arm']==arm]
        summaries[arm]={key:stats([r[key] for r in rows]) for key in ['test64','test128','validation128','fit_seconds','update_seconds','whole_seconds','verification_seconds']}
        summaries[arm]['thresholds']={}
        for threshold in ('0.8','0.85'):
            hits=[r['time_to_validation_quality'][threshold] for r in rows if r['time_to_validation_quality'][threshold]['reached']]
            summaries[arm]['thresholds'][threshold]=dict(reached=len(hits),right_censored=3-len(hits),
                reached_update=[h['update'] for h in hits],reached_seconds=[h['cumulative_method_seconds'] for h in hits])
    paired=[]
    for seed in SEEDS:
        for cp in (64,128):
            native=predictions[f'{seed}_circle_native_{cp}_test_logits'].argmax(1)==test_y
            for arm in ARMS[1:]:
                control=predictions[f'{seed}_{arm}_{cp}_test_logits'].argmax(1)==test_y
                paired.append(dict(seed=seed,checkpoint=cp,control=arm,native_only_correct=int((native&~control).sum()),
                                   control_only_correct=int((~native&control).sum()),both_correct=int((native&control).sum()),
                                   both_incorrect=int((~native&~control).sum()),difference_correct=int(native.sum()-control.sum())))
    report=dict(schema='hcsn-smooth-phase-analysis-v1',checks=checks,all_integrity_checks_pass=all(v is True for k,v in checks.items() if k!='cross_entropy_independent_max_error'),
                aggregate=summaries,rows=table,paired_official_test_counts=paired,numerical_verification=numerical,
                note='Three seeds describe this fixed development benchmark; historical official test is not unseen confirmation. No p-values assume independent writers.')
    (HERE/'analysis_results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(checks=checks,aggregate=summaries),indent=2))
    return report


if __name__=='__main__':
    analyze()
