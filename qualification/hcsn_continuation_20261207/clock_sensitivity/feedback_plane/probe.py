"""Two fixed recurrent axes, actual profiled finite differences, no fresh data."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'response_alignment'));sys.path.insert(0,str(HERE/'dynamic_development'))
from trace import ARMS,SEEDS,TIMES,linear_setup
from verify_trace import assets
from probe_mesh import promoted_model
from train import verified
from feature_contract import augmented
from prediction_head import MemoryGuard
from forward import response
from basis import directions,cone
from geometry import profile,losses,LABELS
from study_v2 import check_protocol,one_thread,sha,write


def run(output,trained,diagnostic,previous,credit,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json');output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter();heads=verified(trained,'heads.npz');cached=verified(trained,'training_arrays.npz')
    initial=verified(diagnostic,'initial_arrays.npz');prior=verified(previous,'training_features.npz')
    inputs=verified(previous,'input_populations.npz')
    cm=json.loads((credit/'MANIFEST.json').read_text())
    if sha(credit/'RESULTS.json')!=cm['RESULTS.json']:raise ValueError('changed scalar credit record')
    scalar=json.loads((credit/'RESULTS.json').read_text())['rows']
    data={'train':(initial['raw'],initial['shared'],cached['train_target']),
        'validation':(inputs['validation'][:64],prior['shared__hold_age__validation'][:,:64,24:],cached['validation_target'])}
    targets={phase:value[2] for phase,value in data.items()}
    guard=MemoryGuard(memory_source)
    memory_values=initial['shared'][0,:,:2]
    memory_before=np.column_stack([guard.memory_read(memory_values,np.full(64,q)) for q in (-1.,1.)])
    def protected():
        if guard.digest()!=guard.initial_digest:raise ArithmeticError('protected slow owner changed')
    def publish(w):
        protected();padded=np.vstack((w,np.zeros((3,4))))
        guard.publish_prediction(padded[:,:2]);guard.publish_prediction(padded[:,2:]);protected()
    pins=dict(json.loads((trained/'START.json').read_text())['source_sha256'])
    for n,s in pins.items():
        if sha(HERE/n)!=s:raise ValueError('changed inherited source')
    paths=list(sorted(Path(__file__).parent.glob('*.py')))+list(sorted(Path(__file__).parent.glob('*.md')))
    for p in paths:pins[str(p.relative_to(HERE))]=sha(p)
    pins['../../hcsn_rollover_audit_20261206/operators.py']=sha(HERE/'../../hcsn_rollover_audit_20261206/operators.py')
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'trained_manifest_sha256':sha(trained/'MANIFEST.json'),'scalar_credit_manifest_sha256':sha(credit/'MANIFEST.json'),
        'epsilon':1e-4,'freedoms_per_model':2,'no_fresh_data_access':True,'no_parameter_promotion':True})
    arrays,rows,calls,fits={},[],[],[];derivative_seconds=0.
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}'
            base=params['recurrent']
            if arm=='ordinary_linear':base=linear_setup(promoted_model('tanh',.025,tables,manifest),params)['recurrent']
            basis,basis_record=directions(base);arrays[key+'__basis']=basis
            scale,output_scale,metric,weight=(heads[key+'__'+n] for n in ('scale','output_scale','metric','aligned_weights'))
            publish(weight);features={};eligibilities={};maximum_replay=0.
            for phase,(raw,shared,target) in data.items():
                values=[]
                for axis in range(2):
                    protected();value=response(arm,params,raw,shared,TIMES,tables,manifest,basis,axis=axis);protected()
                    feature,eligibility=value.pop('features'),value.pop('eligibility')
                    replay=float(abs(feature-cached[key+'__'+phase+'_features']).max());maximum_replay=max(maximum_replay,replay)
                    if replay>1e-12:raise ArithmeticError('matrix tangent changed base feature')
                    if values and not np.array_equal(feature,features[phase]):raise ArithmeticError('direction altered base state')
                    features[phase]=feature;values.append(eligibility)
                    calls.append({'seed':seed,'arm':arm,'phase':phase,'scope':'base_derivative','axis':axis,**value})
                eligibilities[phase]=np.asarray(values)
                arrays[key+'__'+phase+'_features']=features[phase];arrays[key+'__'+phase+'_eligibility']=eligibilities[phase]
            started=time.perf_counter();gradient,wp,details=profile(features,eligibilities,targets,weight,scale,output_scale,metric)
            derivative_seconds+=time.perf_counter()-started;protected()
            arrays[key+'__head_derivatives']=wp
            scalar_row=next(r for r in scalar if (r['seed'],r['arm'])==(seed,arm))
            expected=np.r_[scalar_row['validation_profiled_nmse_gradient_by_world'],scalar_row['gradient']]
            reconstructed=gradient[[2,3,4]]@np.asarray(basis_record['block_frobenius'])
            chain_error=float(abs(reconstructed-expected).max())
            if chain_error>1e-8:raise ArithmeticError('cell-plane scalar chain rule failed')
            numeric=[];feature_errors=[];base_losses=losses(features,targets,weight,scale,output_scale,metric)
            for axis in range(2):
                side_loss=[];side_feature=[]
                for sign in (-1,1):
                    eta=np.zeros(2);eta[axis]=sign*1e-4;values={}
                    for phase,(raw,shared,target) in data.items():
                        protected();value=response(arm,params,raw,shared,TIMES,tables,manifest,basis,eta,axis=None);protected()
                        values[phase]=value.pop('features');value.pop('eligibility')
                        arrays[f'{key}__axis{axis}_{sign}__{phase}_feature']=values[phase]
                        calls.append({'seed':seed,'arm':arm,'phase':phase,'scope':'profiled_fd','axis':axis,'sign':sign,**value})
                    started=time.perf_counter();a,b=augmented(values['train'],targets['train'],scale,output_scale,metric)
                    side_weight=np.linalg.lstsq(a,b,rcond=None)[0]
                    stationarity=float(abs(a.T@(a@side_weight-b)).max())
                    if stationarity>1e-9:raise ArithmeticError('side head solve failed')
                    elapsed=time.perf_counter()-started;publish(side_weight)
                    arrays[f'{key}__axis{axis}_{sign}__weight']=side_weight
                    side_loss.append(losses(values,targets,side_weight,scale,output_scale,metric))
                    side_feature.append(values['train'])
                    fits.append({'seed':seed,'arm':arm,'axis':axis,'sign':sign,'eta':eta.tolist(),
                        'seconds':elapsed,'stationarity':stationarity,'effective_perturbation_norm':float(np.linalg.norm(eta))})
                numeric.append((side_loss[1]-side_loss[0])/2e-4)
                fd=(side_feature[1]-side_feature[0])/2e-4;analytic=eligibilities['train'][axis]
                absolute=float(abs(fd-analytic).max());relative=absolute/max(float(abs(analytic).max()),1e-12)
                if not (relative<=2e-5 or absolute<=1e-10):raise ArithmeticError('matrix eligibility finite difference failed')
                feature_errors.append({'axis':axis,'absolute':absolute,'relative':relative})
            numeric=np.asarray(numeric).T;errors=abs(numeric-gradient)
            relative=errors/np.maximum(np.maximum(abs(numeric),abs(gradient)),1e-10)
            if not np.all((errors<=1e-7)|(relative<=2e-4)):raise ArithmeticError('profiled world derivative failed')
            cones={name:cone(gradient[index],errors[index]) for name,index in
                (('train_worlds',[0,1]),('validation_worlds',[2,3]),('joint_worlds',[0,1,2,3]),('joint_with_objective',[0,1,2,3,4]))}
            rows.append({'seed':seed,'arm':arm,'basis':basis_record,'base_losses':dict(zip(LABELS,base_losses)),
                'gradient_labels':LABELS,'gradients':gradient.tolist(),'numeric_gradients':numeric.tolist(),
                'gradient_errors':errors.tolist(),'gradient_relative_errors':relative.tolist(),
                'feature_fd_errors':feature_errors,'scalar_chain_rule_error':chain_error,
                'maximum_base_replay_error':maximum_replay,'profile_geometry':details,'cones':cones})
            print(json.dumps({'seed':seed,'arm':arm,'gradients':gradient.tolist(),'cones':cones}),flush=True)
    protected()
    memory_after=np.column_stack([guard.memory_read(memory_values,np.full(64,q)) for q in (-1.,1.)])
    if not np.array_equal(memory_before,memory_after):raise ArithmeticError('actual derivative/probe learner altered memory read')
    cache_started=time.perf_counter();np.savez_compressed(output/'plane_arrays.npz',**arrays)
    cache_seconds=time.perf_counter()-cache_started
    write(output/'RESULTS.json',{'rows':rows,'calls':calls,'fits':fits,
        'actual_checkpoint_encoders':sum(len(r['calls']) for r in calls),'actual_new_head_fits':len(fits),
        'qr_factorizations':6,'implicit_head_derivatives':12,'new_populations':0,'promoted_state_updates':0,
        'derivative_seconds':derivative_seconds,'fit_seconds':sum(r['seconds'] for r in fits),
        'cache_seconds':cache_seconds,'cache_compressed_bytes':(output/'plane_arrays.npz').stat().st_size,
        'cache_uncompressed_bytes':sum(a.nbytes for a in arrays.values()),'memory_guard':guard.receipt(),
        'memory_read_bitwise_unchanged':True,'seconds':time.perf_counter()-began,'old_unknown_recomputed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained','diagnostic','previous','credit','memory-source'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained,args.diagnostic,args.previous,args.credit,args.memory_source)
