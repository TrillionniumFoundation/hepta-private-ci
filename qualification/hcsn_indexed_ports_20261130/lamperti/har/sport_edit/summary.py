"""Aggregate four disjoint subject holdouts and account for treatment-specific time."""
import argparse
import json
from pathlib import Path
import numpy as np
from sport import digest

ARMS=('inverse','linear','iterative','bp_mse','bp_ce','warm_ce')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);a=ap.parse_args();root=a.root
    prep=json.loads((root/'preparation.json').read_text());tprep=prep['data_preparation_seconds']
    folds=[json.loads((root/f'fold_{i}.json').read_text()) for i in range(4)]
    preds=[np.load(root/f'predictions_{i}.npz') for i in range(4)]
    for i,fold in enumerate(folds):
        assert digest((root/f'weights_{i}.npz').read_bytes())==fold['weight_sha256']
        assert digest((root/f'predictions_{i}.npz').read_bytes())==fold['predictions_sha256']
    labels=np.concatenate([p['labels'] for p in preds]);sub=np.concatenate([p['subjects'] for p in preds])
    assert len(labels)==1824 and np.array_equal(np.bincount(sub)[1:],np.repeat(228,8))
    rng=np.random.default_rng(81306)
    bootstrap=rng.integers(0,8,(10000,8))
    out={}
    for typ,seeds in [('random',('13','29','61')),('prototype',('prototype',))]:
        rows={};subject={}
        for arm in ('raw',*ARMS):
            answers=[];fit=[];infer=[];charge=[];actuate=[];construct=[];decode=[]
            for seed in seeds:
                key='raw' if arm=='raw' else seed+'_'+arm
                answers.append(np.concatenate([p[key] for p in preds])==labels)
                for f in folds:
                    ck=f['checks'][seed]
                    if arm=='raw':
                        cost=f['raw_fit_seconds'];fo=f['raw_inference_seconds'];cc=iv=0.
                    else:
                        cost=f['arms'][key]['fit_seconds'];fo=f['arms'][key]['inference_seconds']
                        cc=ck['code_construction_seconds'] if arm!='linear' else 0.
                        iv=ck['inverse_seconds'] if arm in ('inverse','iterative','warm_ce') else 0.
                        if arm=='warm_ce':
                            cost+=f['arms'][seed+'_inverse']['fit_seconds']
                    ac=cost+cc+iv;actuate.append(cost);fit.append(ac);infer.append(fo);construct.append(cc);decode.append(iv)
                    charge.append(tprep+f['preprocess_seconds']+ac+fo)
            arr=np.mean(answers,axis=0)
            sa=np.array([arr[sub==k].mean() for k in range(1,9)])
            subject[arm]=sa
            rows[arm]=dict(accuracy=float(arr.mean()),seed_accuracy=[float(z.mean()) for z in answers],
                           by_subject=sa.tolist(),by_activity=[float(arr[labels==j].mean()) for j in range(19)],
                           mean_actuator_fit_seconds=float(np.mean(actuate)),mean_code_construction_seconds=float(np.mean(construct)),
                           mean_target_inverse_seconds=float(np.mean(decode)),mean_all_training_seconds=float(np.mean(fit)),
                           mean_inference_seconds=float(np.mean(infer)),mean_cold_archive_to_test_seconds=float(np.mean(charge)))
        comparisons={}
        for a in ('raw','linear','bp_mse','bp_ce','warm_ce'):
            delta=subject['inverse']-subject[a]
            comparisons[a]=dict(accuracy_delta=float(delta.mean()),subject_bootstrap=np.quantile(delta[bootstrap].mean(1),[.025,.975]).tolist(),
                                ratio_total_training=rows[a]['mean_all_training_seconds']/rows['inverse']['mean_all_training_seconds'],
                                ratio_cold_end_to_end=rows[a]['mean_cold_archive_to_test_seconds']/rows['inverse']['mean_cold_archive_to_test_seconds'])
        primary=rows['inverse']['accuracy']>=max(rows[q]['accuracy'] for q in ('raw','bp_mse','bp_ce','warm_ce'))-.01
        training_speed=all(rows['inverse']['mean_all_training_seconds']<rows[q]['mean_all_training_seconds'] for q in ('bp_mse','bp_ce','warm_ce'))
        out[typ]={'arms':rows,'inverse_minus_control':comparisons,'quality_pass':primary,'speed_pass':training_speed,'joint_pass':primary and training_speed}
    lims={name:max(f['checks'][seed][name] for f in folds for seed in ('13','29','61','prototype')) for name in ('inverse_max_logit_error','cg_test_logit_error')}
    lims.update({name:max(f['checks']['13'][name] for f in folds) for name in ('ce_directional_error','mse_directional_error')})
    result={'preparation':prep,'summary':out,'verification':lims,
            'timing_protocol':'Four independent CPU workers, each pinned to one different logical core 3–6, OMP/OpenBLAS=1. Mean cold charges full 1824-file-feature extraction to every fit, and includes fit, code, inverse, normalization/loading and held inference. Warm starts also charge direct parameter solve.'}
    (root/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
