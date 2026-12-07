"""One verified local recurrent direction after correcting the response objective."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'response_alignment'))
from trace import ARMS,SEEDS,TIMES
from verify_trace import assets
from feature_contract import augmented,MESH
from train import verified
from response_forward import response
from study_v2 import check_protocol,one_thread,sha,write


def geometry(feature,eligibility,target,weight,scale,output_scale,metric):
    a,b=augmented(feature,target,scale,output_scale,metric)
    e=eligibility/scale;half=len(e)//2;n=e.shape[0]*e.shape[1]
    ap=np.vstack((e.reshape(-1,26)/np.sqrt(n),np.zeros((26,26)),
        np.sqrt(MESH/(half*e.shape[1]))*(e[:half]-e[half:]).reshape(-1,26)))
    residual=a@weight-b;rhs=-ap.T@residual-a.T@ap@weight
    _,r=np.linalg.qr(a,mode='reduced');wp=np.linalg.solve(r,np.linalg.solve(r.T,rhs))
    rp=ap@weight+a@wp;gradient=float(2*np.sum(residual*(ap@weight))/4)
    cancellation=abs(gradient-float(2*np.sum(residual*rp)/4))
    solve_error=float(np.linalg.norm(a.T@a@wp-rhs)/max(np.linalg.norm(rhs),1e-300))
    if cancellation>1e-8 or solve_error>1e-8:raise ArithmeticError('profiled derivative residual failed')
    z=(feature/scale).reshape(-1,26);ef=e.reshape(-1,26);y=(target/output_scale).reshape(-1,4)
    u,s,_=np.linalg.svd(z,full_matrices=False);rank=int(np.sum(s>s[0]*1e-10));u=u[:,:rank]
    novel=ef-u@(u.T@ef);direction=novel@weight;data_residual=z@weight-y
    return wp,{'gradient':gradient,'profiled_gn_curvature':float(2*np.sum(rp*rp)/4),
        'solve_relative_residual':solve_error,'envelope_cancellation_error':cancellation,
        'stationarity':float(abs(a.T@residual).max()),'augmented_condition_number':float(np.linalg.cond(a)),
        'rank':rank,'singular_values':s.tolist(),'eligibility_norm':float(np.linalg.norm(ef)),
        'novel_eligibility_fraction':float(np.linalg.norm(novel)/max(np.linalg.norm(ef),1e-300)),
        'novel_prediction_direction_norm':float(np.linalg.norm(direction)),
        'novel_direction_residual_cosine':float(np.sum(direction*data_residual)/max(np.linalg.norm(direction)*np.linalg.norm(data_residual),1e-300)),
        'unregularized_span_residual_nmse':float(np.mean((y-u@(u.T@y))**2))}


def run(output,trained,diagnostic,previous):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json');output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter();heads=verified(trained,'heads.npz');cached=verified(trained,'training_arrays.npz')
    initial=verified(diagnostic,'initial_arrays.npz');prior=verified(previous,'training_features.npz')
    inputs=verified(previous,'input_populations.npz')
    data={'train':(initial['raw'],initial['shared'],cached['train_target']),
        'validation':(inputs['validation'][:64],prior['shared__hold_age__validation'][:,:64,24:],cached['validation_target'])}
    pins=dict(json.loads((trained/'START.json').read_text())['source_sha256'])
    for n,s in pins.items():
        if sha(HERE/n)!=s:raise ValueError('changed inherited source')
    for p in [*sorted(Path(__file__).parent.glob('*.py')),Path(__file__).with_name('PROTOCOL.md')]:pins[str(p.relative_to(HERE))]=sha(p)
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'trained_manifest_sha256':sha(trained/'MANIFEST.json'),'no_fresh_data_access':True,'new_fits':0,'parameter_updates':0,'epsilon':1e-4})
    rows,calls,arrays=[],[],{}
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            key=f'{seed}__{arm}';values={}
            scale,output_scale,metric,weight=(heads[key+'__'+n] for n in ('scale','output_scale','metric','aligned_weights'))
            for phase,(raw,shared,target) in data.items():
                result=response(arm,params,raw,shared,TIMES,tables,manifest)
                feature,eligibility=result.pop('features'),result.pop('eligibility')
                replay=float(abs(feature-cached[key+'__'+phase+'_features']).max())
                if replay>1e-12:raise ArithmeticError('response trace changed aligned feature')
                values[phase]=(feature,eligibility);arrays[key+'__'+phase+'_feature']=feature
                arrays[key+'__'+phase+'_eligibility']=eligibility
                calls.append({'seed':seed,'arm':arm,'phase':phase,'theta':1.,'feature_replay_error':replay,**result})
            feature,eligibility=values['train'];target=data['train'][2]
            wp,metrics=geometry(feature,eligibility,target,weight,scale,output_scale,metric)
            sides=[];losses=[]
            for sign in (-1,1):
                value=response(arm,params,*data['train'][:2],TIMES,tables,manifest,theta=1+sign*1e-4,dtheta=0.)
                side=value.pop('features');value.pop('eligibility');sides.append(side)
                a,b=augmented(side,target,scale,output_scale,metric);losses.append(float(np.sum((a@weight-b)**2)/4))
                arrays[f'{key}__side_{sign}_feature']=side
                calls.append({'seed':seed,'arm':arm,'phase':'train_fd','theta':1+sign*1e-4,**value})
            numeric=(sides[1]-sides[0])/2e-4;absolute=float(abs(numeric-eligibility).max())
            relative=absolute/max(float(abs(eligibility).max()),1e-12)
            numeric_gradient=(losses[1]-losses[0])/2e-4;gerror=abs(numeric_gradient-metrics['gradient'])
            grel=gerror/max(abs(numeric_gradient),abs(metrics['gradient']),1e-10)
            if not (relative<=2e-5 or absolute<=1e-10) or not (grel<=2e-4 or gerror<=1e-7):raise ArithmeticError('fixed derivative check failed')
            xv,ev=values['validation'];yv=data['validation'][2]
            prediction=(xv/scale)@weight*output_scale
            derivative=((ev/scale)@weight+(xv/scale)@wp)*output_scale
            zero=np.mean(yv**2,axis=1);val_gradient=2*np.mean((prediction-yv)*derivative,axis=1)/zero
            arrays[key+'__head_derivative']=wp;arrays[key+'__validation_prediction_derivative']=derivative
            rows.append({'seed':seed,'arm':arm,**metrics,'feature_fd_absolute':absolute,'feature_fd_relative':relative,
                'objective_fd_absolute':gerror,'objective_fd_relative':grel,
                'validation_profiled_nmse_gradient_by_world':[float(val_gradient[:,:2].mean()),float(val_gradient[:,2:].mean())],
                'local_validation_sign_agreement':[bool(metrics['gradient']*val_gradient[:,c:c+2].mean()>0) for c in (0,2)]})
            print(json.dumps(rows[-1]),flush=True)
    np.savez_compressed(output/'direction_arrays.npz',**arrays)
    write(output/'RESULTS.json',{'rows':rows,'calls':calls,'actual_checkpoint_encoders':sum(len(r['calls']) for r in calls),
        'new_head_fits':0,'state_parameter_updates':0,'new_populations':0,'seconds':time.perf_counter()-began,
        'cache_compressed_bytes':(output/'direction_arrays.npz').stat().st_size,
        'original_unknown_recomputed':False,'global_expressivity_or_utility_claimed':False})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained','diagnostic','previous'):parser.add_argument('--'+n,required=True,type=Path)
    args=parser.parse_args();run(args.output,args.trained,args.diagnostic,args.previous)
