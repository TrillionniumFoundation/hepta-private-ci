"""Train-only invertible geometry and two predeclared, equally budgeted head fits."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'dynamic_development'))
from trace import ARMS,SEEDS
from head_geometry import METHODS,geometry,fit,objective,predict,scores,original_condition
from study_v2 import check_protocol,one_thread,sha,write
from prediction_head import MemoryGuard


def verified(folder,name):
    manifest=json.loads((folder/'MANIFEST.json').read_text())
    if sha(folder/name)!=manifest[name]:raise ValueError('changed original frozen data: '+name)
    return np.load(folder/name,allow_pickle=False)


def run(output,diagnostic,previous,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json')
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    initial=verified(diagnostic,'initial_arrays.npz')
    prior=verified(previous,'training_features.npz')
    y=initial['target'];yv=np.concatenate((prior['target__validation__linear_filter'][:,:64],
        prior['target__validation__nonlinear_coupled_flow'][:,:64]),axis=-1)
    guard=MemoryGuard(memory_source);before=guard.digest()
    folder=Path(__file__).resolve().parent
    paths=list(sorted(folder.glob('*.py')))+[folder/'PROTOCOL.md',HERE/'state_learning/trace.py',
        HERE/'state_learning/readout_credit.py',HERE/'state_development/recurrent_trace.py',HERE/'state_development/memory_probe.py',
        HERE/'state_development/verify_trace.py',HERE/'state_development/gated_trace.py',
        HERE/'dynamic_development/task_family.py',HERE/'dynamic_development/prediction_head.py']
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':{str(p.relative_to(HERE)):sha(p) for p in paths},
        'diagnostic_manifest_sha256':sha(diagnostic/'MANIFEST.json'),'previous_manifest_sha256':sha(previous/'MANIFEST.json'),
        'theta':1.,'methods':METHODS,'new_populations_generated':False,'new_feedback_directions':0,
        'memory_guard_before':guard.receipt()})
    rows,heads,validation_arrays=[],{},{}
    for seed in SEEDS:
        for arm in ARMS:
            key=f'{seed}__{arm}'
            x=initial[key+'__features'];xv=prior[key+'__validation'][:,:64]
            center,scale,output_scale=(initial[key+'__'+n] for n in ('center','scale','output_scale'))
            started=time.perf_counter();transform,metric,eigenvalues=geometry(x,center,scale)
            geometry_seconds=time.perf_counter()-started
            weights={'original':initial[key+'__weights']};fits={
                'original':{'reused_original_diagnostic_head':True,'augmented_condition_number':original_condition(x,center,scale)}}
            for method in METHODS[1:]:
                started=time.perf_counter();weights[method],fits[method]=fit(x,y,center,scale,output_scale,transform,method=='transported')
                fits[method]['seconds']=time.perf_counter()-started
                guard.publish_prediction(weights[method][:,:2]);guard.publish_prediction(weights[method][:,2:])
            old={m:objective(x,y,w,center,scale,output_scale,np.eye(28)) for m,w in weights.items()}
            changed={m:objective(x,y,w,center,scale,output_scale,metric) for m,w in weights.items()}
            if old['original']>old['changed_metric']+1e-10 or changed['changed_metric']>changed['original']+1e-10:
                raise ArithmeticError('cross-objective optimum check failed')
            equivalent=max(float(abs(predict(data,weights['original'],center,scale,output_scale)-
                predict(data,weights['transported'],center,scale,output_scale)).max()) for data in (x,xv))
            if equivalent>1e-8 or abs(old['original']-old['transported'])>1e-10:
                raise ArithmeticError('transported objective was not numerically equivalent')
            leverage=np.sum((((x-center)/scale)@transform)**2,axis=-1)
            for name,value in (('center',center),('scale',scale),('output_scale',output_scale),
                ('transform',transform),('metric',metric),('eigenvalues',eigenvalues)):
                heads[key+'__'+name]=value
            for method,weight in weights.items():
                heads[key+'__'+method+'_weights']=weight
                score=scores(xv,yv,weight,center,scale,output_scale,transform)
                validation_arrays[key+'__'+method+'__prediction']=score['prediction']
                rows.append({'model_seed':seed,'arm':arm,'method':method,'fitted_coefficients':116,
                    'new_head_fits':0 if method=='original' else 1,'training_geometry_seconds':geometry_seconds if method=='original' else 0.,
                    'fit_metrics':fits.get(method,{'reused_original_diagnostic_head':True}),
                    'original_training_objective':old[method],'changed_training_objective':changed[method],
                    'transport_equivalence_max_abs_train_validation':equivalent,
                    'validation_mean_nmse':float(score['nmse'].mean()),'validation_mse':score['mse'].tolist(),
                    'validation_maximum_mesh_nmse':float(score['mesh_nmse'].max()),
                    'train_leverage_mean':float(leverage.mean()),'train_leverage_maximum':float(leverage.max()),
                    'train_covariance_eigenvalues':eigenvalues.tolist()})
            print(json.dumps({'seed':seed,'arm':arm,'transport_error':equivalent,
                'validation':{r['method']:r['validation_mean_nmse'] for r in rows[-3:]}}),flush=True)
    if guard.digest()!=before:raise ArithmeticError('geometry/head learner changed protected memory bytes')
    np.savez_compressed(output/'heads.npz',**heads)
    np.savez_compressed(output/'validation_predictions.npz',**validation_arrays,target=yv)
    write(output/'RESULTS.json',{'rows':rows,'actual_new_head_fits':12,'reused_baseline_heads':6,
        'prior_diagnostic_total_head_fits':18,'state_parameter_updates':0,'new_encoders':0,
        'memory_guard':guard.receipt(),'seconds':time.perf_counter()-began,'no_method_selection':True})
    write(output/'HEAD_SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'sha256':{p.name:sha(p) for p in (output/'START.json',output/'RESULTS.json',output/'heads.npz')},
        'new_populations_not_yet_generated':True})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('output','diagnostic','previous','memory-source'):parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.diagnostic,args.previous,args.memory_source)
