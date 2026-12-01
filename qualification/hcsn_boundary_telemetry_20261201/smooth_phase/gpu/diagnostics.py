"""Post-result diagnosis on the predefined validation rows only; no retraining.

All original budgets, thresholds, models, checkpoints, and GPU results stay
frozen. These are descriptive checks, not a prospective hypothesis test.
"""
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from replay import F,step,unpack

HERE=Path(__file__).resolve().parent
ARMS=('circle_native','circle_plain','circle_plain_rate','tanh_rnn')


def quantiles(x):
    a=np.asarray(x)
    return dict(zip(('minimum','p10','median','p90','maximum'),map(float,np.quantile(a,[0,.1,.5,.9,1]))))


def trace(x,w,coeff,arm):
    r=np.zeros((len(x),24),dtype=F);phi=r.copy();total=r.copy();tokens=[]
    for index,token in enumerate(x.transpose(1,0,2)):
        p=token@w['input.weight'].T+w['input.bias']+r@w['recurrent.weight'].T
        if arm=='tanh_rnn':
            r=np.tanh(p)
            tokens.append(dict(token=index+1,preactivation=quantiles(p),state=quantiles(r),
                               activation_derivative=quantiles(1-r**2),absolute_state_above_099_fraction=float(np.mean(abs(r)>.99))))
        else:
            sigmoid=F(1)/(F(1)+np.exp(-p))
            drive=F(1.4)*sigmoid-F(.2)
            phi=step(phi,drive,coeff,arm)
            r=np.sin(phi*F(.5))**2
            tokens.append(dict(token=index+1,drive=quantiles(drive),phase=quantiles(phi),readout=quantiles(r),
                drive_derivative=quantiles(F(1.4)*sigmoid*(F(1)-sigmoid)),
                sigmoid_outside_001_099_fraction=float(np.mean((sigmoid<.01)|(sigmoid>.99))),
                absolute_readout_phase_derivative=quantiles(abs(F(.5)*np.sin(phi))),
                absolute_readout_phase_derivative_below_005_fraction=float(np.mean(abs(F(.5)*np.sin(phi))<.05)),
                integer_crossings_total=int(np.floor((phi+F(np.pi))/(F(2)*F(np.pi))).sum())))
        total+=r
    feature=np.concatenate((total/F(8),r),axis=1)
    feature=(feature-feature.mean(1,keepdims=True))/np.sqrt(feature.var(1,keepdims=True)+F(1e-5))
    logits=feature@w['head.weight'].T+w['head.bias']
    singular=np.linalg.svd(feature.astype(float)-feature.mean(0,dtype=float),compute_uv=False)
    power=singular**2
    geometry=dict(effective_rank=float(power.sum()**2/np.sum(power**2)),
                  components_for_90_percent=int(np.searchsorted(np.cumsum(power)/power.sum(),.9)+1),
                  components_for_99_percent=int(np.searchsorted(np.cumsum(power)/power.sum(),.99)+1),
                  singular_values=singular.tolist())
    return feature,logits,dict(tokens=tokens,feature_geometry=geometry)


def main():
    start=perf_counter()
    result=json.loads((HERE/'result.json').read_text())
    fixture=np.load(HERE/'fixture.npz',allow_pickle=False)
    index=fixture['val_index'];raw=fixture['train_raw'][index].astype(F).reshape(-1,8,2)
    x=(raw-fixture['mean'].astype(F))/fixture['std'].astype(F)
    y=fixture['train_label'][index]
    rows=[];initial={}
    for row in result['rows']:
        if row['arm'] not in ARMS:continue
        for checkpoint in (row['checkpoints'][0],row['checkpoints'][-1]):
            w=unpack(checkpoint['parameter_state'])
            feature,z,summary=trace(x,w,fixture['coeff32'],row['arm'])
            summary.update(seed=row['seed'],arm=row['arm'],update=checkpoint['update'],
                           validation_accuracy=float(np.mean(z.argmax(1)==y)),
                           validation_cross_entropy=float(np.mean(np.logaddexp.reduce(z.astype(float),axis=1)-z[np.arange(len(z)),y])),
                           weight_frobenius_norms={k:float(np.linalg.norm(v)) for k,v in w.items()})
            rows.append(summary)
            if checkpoint['update']==0:initial[row['seed'],row['arm']]=(feature,z,checkpoint['parameter_state'])
    comparisons=[]
    for seed in result['protocol']['seeds']:
        native,nz,nw=initial[seed,'circle_native']
        for arm in ('circle_plain','circle_plain_rate'):
            plain,pz,pw=initial[seed,arm]
            assert all(nw[k]['sha256']==pw[k]['sha256'] for k in nw)
            comparisons.append(dict(seed=seed,control=arm,identical_parameter_hashes=True,
                feature_relative_frobenius_difference=float(np.linalg.norm(native-plain)/np.linalg.norm(plain)),
                feature_row_cosine_mean=float(np.mean(np.sum(native*plain,axis=1)/(np.linalg.norm(native,axis=1)*np.linalg.norm(plain,axis=1)))),
                validation_logits_max_difference=float(abs(nz-pz).max()),
                validation_prediction_disagreements=int(np.sum(nz.argmax(1)!=pz.argmax(1)))))
    losses=[dict(seed=r['seed'],arm=r['arm'],mean_first8_training_loss=float(np.mean(r['training_losses'][:8])),
                 mean_last8_training_loss=float(np.mean(r['training_losses'][-8:])),
                 recorded_max_gradient_norm_before_clip=r['gradient_norm_before_clip_max'],
                 note='Per-update gradient norms and clip fractions were not archived; a maximum cannot diagnose the final gradient.') for r in result['rows']]
    output=dict(schema='hcsn-smooth-phase-validation-diagnosis-v1',elapsed_seconds=perf_counter()-start,
                declared_after_observing_results=True,training_changed=False,official_test_used=False,
                validation_n=len(index),rows=rows,same_initial_weights_comparisons=comparisons,training_loss_summary=losses,
                note='Descriptive development diagnosis; no hyperparameter selection or new training. Low rank and absence of crossings are observations, not causal proof.')
    (HERE/'diagnostics_results.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(comparisons=comparisons,final=[dict(seed=r['seed'],arm=r['arm'],effective_rank=r['feature_geometry']['effective_rank'],final_token=r['tokens'][-1]) for r in rows if r['update']==128]),indent=2))


if __name__=='__main__':
    main()
