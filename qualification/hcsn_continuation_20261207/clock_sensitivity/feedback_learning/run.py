"""Finite common-descent learning with measured numerical floors, no fresh data."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import time
import numpy as np
from learner_context import (HERE,ARMS,SEEDS,Context,MemoryGuard,verified,protected,publish,
    profile,cone,LABELS,EPSILON,STEPS,RADIUS,ITERATIONS,retention)
from study_v2 import check_protocol,one_thread,sha,write


def learn(context,cached):
    c=context;eta=np.zeros(2);selected=c.original.copy();iterations=[];accepted=0
    original_scores=original_losses=final_features=None;stop='iteration_budget'
    for iteration in range(ITERATIONS):
        prefix=f'iteration{iteration}';features=None;eligibilities={phase:[] for phase in c.data}
        for axis in (0,1):
            value,tangent=c.encode(eta,axis,prefix+f'_axis{axis}')
            if features is not None and any(not np.array_equal(value[p],features[p]) for p in c.data):
                raise ArithmeticError('direction changed base state')
            features=value
            for phase in c.data:eligibilities[phase].append(tangent[phase])
        if iteration==0:
            if any(abs(features[p]-cached[c.key+'__'+p+'_features']).max()>1e-12 for p in c.data):
                raise ArithmeticError('changed aligned base representation')
            original_losses,original_scores=c.evaluate(features,c.original);final_features=features
        weight=c.fit(features,eta,prefix+'_center');current,scores=c.evaluate(features,weight)
        if iteration==0 and abs(current-original_losses).max()>1e-10:raise ArithmeticError('base head refit drift')
        gradient,wp,geometry=c.derivative(features,{p:np.asarray(v) for p,v in eligibilities.items()},weight)
        c.arrays[c.key+'__'+prefix+'__head_derivatives']=wp
        angular=cone(gradient,np.zeros_like(gradient))
        record={'iteration':iteration,'eta_before':eta.tolist(),'losses_before':current.tolist(),
            'gradients':gradient.tolist(),'profile_geometry':geometry,'angular_geometry_only':angular,'trials':[]}
        iterations.append(record)
        if not angular['usable']:stop='no_usable_angular_cone';break
        direction=np.asarray(angular['direction']);analytic=gradient@direction
        repeated,_=c.encode(eta,None,prefix+'_repeat');rw=c.fit(repeated,eta,prefix+'_repeat')
        repeat_losses,_=c.evaluate(repeated,rw);repeat_error=abs(repeat_losses-current)
        record['repeat_feature_error']=max(float(abs(repeated[p]-features[p]).max()) for p in c.data)
        record['repeat_loss_error']=repeat_error.tolist()
        side=[]
        for sign in (-1,1):
            probe=eta+sign*EPSILON*direction;admission=c.admission(probe)
            if not admission['radius_pass'] or not admission['proposal_pass']:
                record['unavailable_fd_probe']={'sign':sign,**admission};stop='fd_probe_outside_domain';break
            f,_=c.encode(probe,None,prefix+f'_fd{sign}');w=c.fit(f,probe,prefix+f'_fd{sign}')
            side.append(c.evaluate(f,w)[0])
        if len(side)!=2:break
        numeric=(side[1]-side[0])/(2*EPSILON);error=abs(numeric-analytic)
        relative=error/np.maximum(np.maximum(abs(numeric),abs(analytic)),1e-10)
        finite_difference=bool(np.all((error<=1e-7)|(relative<=2e-4)))
        sign_margin=bool(np.all(-analytic>10*(error+repeat_error/EPSILON)))
        record.update(directional_derivative=analytic.tolist(),directional_fd=numeric.tolist(),
            directional_fd_error=error.tolist(),directional_fd_relative_error=relative.tolist(),
            directional_fd_pass=finite_difference,directional_sign_margin_pass=sign_margin)
        if not finite_difference or not sign_margin:stop='direction_numerically_unavailable';break
        found=False
        for step in STEPS:
            proposal=eta+step*direction;admission=c.admission(proposal)
            trial={'step':step,'eta':proposal.tolist(),'admission':admission,'accepted':False};record['trials'].append(trial)
            if not admission['radius_pass'] or not admission['proposal_pass']:
                trial['reason']='parameter_domain';continue
            f,_=c.encode(proposal,None,prefix+f'_step{step}');w=c.fit(f,proposal,prefix+f'_step{step}')
            value,scored=c.evaluate(f,w);actual=current-value;predicted=-step*analytic
            floor=128*np.finfo(float).eps*np.maximum(1,abs(current))
            numeric_floor=10*(step*error+repeat_error)
            required=np.maximum(np.maximum(.1*predicted,numeric_floor),floor)
            keep=retention(scored,original_scores)
            passed=bool(np.all(actual>required) and keep['all_original_views_pass'] and keep['mesh_pass'])
            trial.update(losses=value.tolist(),actual_improvement=actual.tolist(),predicted_improvement=predicted.tolist(),
                required_improvement=required.tolist(),numeric_floor=numeric_floor.tolist(),fp_floor=floor.tolist(),
                retention=keep,scores=scored,accepted=passed)
            if passed:
                if np.linalg.norm(proposal-eta)<=1e-12:raise ArithmeticError('accepted no parameter movement')
                eta=proposal;selected=w;final_features=f;accepted+=1;found=True;break
        if not found:stop='all_fixed_trial_steps_rejected';break
    publish(c.guard,selected);final,final_scores=c.evaluate(final_features,selected)
    result={'seed':c.seed,'arm':c.arm,'basis':c.basis_record,'eta':eta.tolist(),
        'effective_perturbation_frobenius':float(np.linalg.norm(eta)),'accepted_updates':accepted,'stop':stop,
        'loss_labels':LABELS,'original_losses':original_losses.tolist(),'final_losses':final.tolist(),
        'final_to_original_ratios':(final/original_losses).tolist(),'actual_net_improvement':(original_losses-final).tolist(),
        'original_scores':original_scores,'final_scores':final_scores,'final_retention':retention(final_scores,original_scores),
        'iterations':iterations,'calls':c.calls,'fits':c.fits,'derivative_seconds':c.derivative_seconds,
        'qr_factorizations':c.derivatives,'implicit_head_derivatives':2*c.derivatives}
    return selected,result


def run(output,trained,diagnostic,previous,plane,memory_source):
    one_thread();check_protocol(HERE/'fresh_v2/PROTOCOL.json');output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter();heads=verified(trained,'heads.npz');cached=verified(trained,'training_arrays.npz')
    initial=verified(diagnostic,'initial_arrays.npz');prior=verified(previous,'training_features.npz')
    inputs=verified(previous,'input_populations.npz');plane_manifest=json.loads((plane/'MANIFEST.json').read_text())
    for n in ('START.json','RESULTS.json'):
        if sha(plane/n)!=plane_manifest[n]:raise ValueError('changed prior plane record')
    pins=dict(json.loads((plane/'START.json').read_text())['source_sha256'])
    if any(sha(HERE/n)!=s for n,s in pins.items()):raise ValueError('changed inherited source')
    folder=Path(__file__).resolve().parent
    for p in [*sorted(folder.glob('*.py')),folder/'PROTOCOL.md']:pins[str(p.relative_to(HERE))]=sha(p)
    guard=MemoryGuard(memory_source);values=initial['shared'][0,:,:2]
    before=np.column_stack([guard.memory_read(values,np.full(64,q)) for q in (-1.,1.)])
    data={'train':(initial['raw'],initial['shared'],cached['train_target']),
        'validation':(inputs['validation'][:64],prior['shared__hold_age__validation'][:,:64,24:],cached['validation_target'])}
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'parent_manifests':{str(p):sha(p/'MANIFEST.json') for p in (trained,diagnostic,previous,plane)},
        'train_population':900101,'validation_population':900103,'indices':list(range(64)),
        'free_state_parameters_per_model':2,'head_coefficients':104,'radius':RADIUS,
        'steps':STEPS,'iterations':ITERATIONS,'epsilon':EPSILON,'fresh_population_not_generated':True})
    arrays,sealed,records={},{},[]
    for seed in SEEDS:
        for arm in ARMS:
            c=Context(seed,arm,data,heads,guard,arrays);weight,record=learn(c,cached);records.append(record)
            for name,value in (('basis',c.basis),('eta',np.asarray(record['eta'])),('baseline_weights',c.original),
                    ('learned_weights',weight),('scale',c.scale),('output_scale',c.output_scale),('metric',c.metric)):
                sealed[c.key+'__'+name]=value
            print(json.dumps({k:record[k] for k in ('seed','arm','eta','accepted_updates','stop','final_to_original_ratios','final_retention')}),flush=True)
    protected(guard)
    after=np.column_stack([guard.memory_read(values,np.full(64,q)) for q in (-1.,1.)])
    if not np.array_equal(before,after):raise ArithmeticError('state/head learner changed protected memory reads')
    cache_started=time.perf_counter();np.savez_compressed(output/'heads.npz',**sealed)
    np.savez_compressed(output/'learning_arrays.npz',**arrays);cache_seconds=time.perf_counter()-cache_started
    write(output/'RESULTS.json',{'records':records,'state_updates':sum(r['accepted_updates'] for r in records),
        'head_fits':sum(len(r['fits']) for r in records),
        'actual_checkpoint_encoders':sum(len(c['calls']) for r in records for c in r['calls']),
        'qr_factorizations':sum(r['qr_factorizations'] for r in records),
        'implicit_head_derivatives':sum(r['implicit_head_derivatives'] for r in records),
        'cache_seconds':cache_seconds,'cache_compressed_bytes':sum((output/n).stat().st_size for n in ('heads.npz','learning_arrays.npz')),
        'cache_uncompressed_bytes':sum(a.nbytes for a in [*arrays.values(),*sealed.values()]),
        'memory_guard':guard.receipt(),'memory_read_bitwise_unchanged':True,'new_populations':0,
        'old_unknown_recomputed':False,'old_six_seed_gate':None,'seconds':time.perf_counter()-began})
    write(output/'HEAD_SEAL.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'sha256':{p.name:sha(p) for p in (output/'START.json',output/'RESULTS.json',output/'heads.npz')},
        'fresh_population_not_generated':True})
    write(output/'MANIFEST.json',{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained','diagnostic','previous','plane','memory-source'):parser.add_argument('--'+n,required=True,type=Path)
    a=parser.parse_args();run(a.output,a.trained,a.diagnostic,a.previous,a.plane,a.memory_source)
