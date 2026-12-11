"""Pure NumPy archive checks; no model import, random generation, or fitting.

The verifier certifies saved arithmetic, data semantics, selection and coverage.
It is not an independent reimplementation of hidden renewal dynamics.
"""
from fractions import Fraction
import hashlib
import json

import numpy as np

SLICES = {'readout':slice(112,120),'offset':slice(120,121)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mse(pred,target):
    return float(np.mean((np.asarray(pred,dtype=float)-np.asarray(target,dtype=float))**2))


def verify(output, fit_report, SEEDS, ARMS, CHECKPOINTS, CAPS, TEST_SEEDS):
    evaluation = json.loads((output/'EVALUATION.json').read_text())
    for name,value in evaluation['files_sha256'].items():
        if digest(output/name) != value:
            raise ValueError('evaluation artifact hash mismatch: '+name)
    replay_error,loss_error,selection_errors,checked = 0.,0.,0,0
    fit_heads,rounding_fraction,objective_error = 0,0.,0.
    expected_attempts = {(s,a) for s in SEEDS for a in ARMS}
    if len(fit_report['attempts']) != 9 or {(r['seed'],r['arm']) for r in fit_report['attempts']} != expected_attempts:
        raise ValueError('all nine declared attempts must be retained')
    def require(condition, label):
        if not condition:
            raise ValueError(label)
    def head_budget(params,scale,cap):
        require(params.shape==(121,) and params.dtype==np.float32 and np.isfinite(params).all(),'serialized parameter vector')
        require(scale.shape==(8,) and scale.dtype==np.float32 and np.isfinite(scale).all() and np.all(scale>0),'positive serialized scales')
        rational = [Fraction(float(a))/Fraction(float(s)) for a,s in zip(params[SLICES['readout']],scale)]
        require(sum((a*a for a in rational),Fraction(0)) <= Fraction(float(cap))**2,'exact serialized raw-head norm budget')
    def head_replay(feature,prediction,params,center,scale,cap):
        nonlocal replay_error,rounding_fraction
        require(all(np.isfinite(v).all() for v in (feature,prediction,params,center,scale)),'nonfinite head archive')
        require(all(v.dtype == np.float32 for v in (feature,prediction,params,center,scale)),'head archive must be native FP32')
        require(np.all(scale > 0),'positive head scales')
        w = params[SLICES['readout']].astype(float)
        bias = float(params[SLICES['offset']][0])
        head_budget(params,scale,cap)
        reference = ((feature.astype(float)-center.astype(float))/scale.astype(float))@w+bias
        # Eight products, at most seven dot additions, centering/division, bias:
        # gamma64 conservatively covers either serial or FMA/reduction order.
        # TF32 is disabled in the pinned runner and qualification runtime.
        u32,u64 = 2.**-24,2.**-53
        gamma = 64*u32/(1-64*u32)+64*u64/(1-64*u64)
        majorant = ((abs(feature.astype(float))+abs(center.astype(float)))/scale.astype(float))@abs(w)+abs(bias)
        underflow = 128*float(np.finfo(np.float32).smallest_subnormal)*(1+np.sum(abs(w)*(1+1/scale.astype(float))))
        envelope = gamma*majorant+underflow
        error = abs(reference-prediction.astype(float))
        require(np.all(error <= envelope),'stored head arithmetic exceeds FP32 rounding bound')
        replay_error = max(replay_error,float(np.max(error/(1+abs(reference)))))
        rounding_fraction = max(rounding_fraction,float(np.max(np.divide(error,envelope,out=np.zeros_like(error),where=envelope>0))))
    def population_semantics(population_file):
        inputs,target = population_file['inputs'],population_file['target']
        require(inputs.dtype == target.dtype == np.float32 and np.isfinite(inputs).all() and np.isfinite(target).all(),'population arithmetic')
        require(inputs.shape == (len(target),40,5),'population input shape')
        ticks = np.arange(40)[None,:]
        first = ticks<4
        starts = population_file['second_start']
        require(np.all((starts>=14)&(starts<=20)),'second message starts')
        second = (ticks>=starts[:,None])&(ticks<starts[:,None]+4)
        a,b,q = (population_file[k] for k in ('a','b','query'))
        require(np.all(abs(q)==1),'sign query')
        require(np.array_equal(inputs[:,:,0],first*a[:,None]) and np.array_equal(inputs[:,:,1],np.broadcast_to(first,inputs.shape[:2])),'first content semantics')
        require(np.array_equal(inputs[:,:,2],second*b[:,None]) and np.array_equal(inputs[:,:,3],second),'second content semantics')
        require(np.array_equal(inputs[:,:,4],(ticks>=30)*q[:,None]),'query semantics')
        require(np.array_equal(target,np.where(q>0,a,b)),'independent selected-content target')
    candidates = {}
    candidate_seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    expected_candidate_files = {'reference_saturation.npz','FIT.json','QUALIFICATION.json','SOURCE_SEAL.json'} | {label+'_'+str(s)+'.npz' for s in SEEDS for label in ('training','validation')}
    for row in fit_report['attempts']:
        if row['status'] != 'complete':
            require(row['status']=='failed','declared attempt status')
            if 'partial_file' in row:
                require(candidate_seal['files'].get(row['partial_file'])==row['partial_sha256']==digest(output/row['partial_file']),'failed partial-state seal')
                expected_candidate_files.add(row['partial_file'])
            else:
                require('partial_capture_error' in row,'failure capture outcome retained')
            continue
        require(candidate_seal['files'].get(row['candidate_file'])==row['sha256']==digest(output/row['candidate_file']),'complete candidate seal')
        expected_candidate_files.add(row['candidate_file'])
        saved = np.load(output/row['candidate_file'],allow_pickle=False)
        train = np.load(output/f'training_{row["seed"]}.npz',allow_pickle=False)
        val = np.load(output/f'validation_{row["seed"]}.npz',allow_pickle=False)
        population_semantics(train)
        population_semantics(val)
        center = saved['initial_train_features'].astype(float).mean(0).astype(np.float32)
        scale = np.maximum(saved['initial_train_features'].astype(float).std(0),.001).astype(np.float32)
        if not np.array_equal(center,saved['center']) or not np.array_equal(scale,saved['scale']):
            raise ValueError('normalization is not the frozen training-only normalization')
        scores = [mse(p,val['target']) for p in saved['checkpoint_validation_predictions']]
        frozen = [mse(p,val['target']) for p in saved['frozen_validation_predictions']]
        selection_errors += int(int(np.argmin(scores))!=row['selected_checkpoint_index'])
        selection_errors += int(int(np.argmin(frozen))!=row['selected_frozen_index'])
        require(np.allclose(scores,row['all_checkpoint_validation_mse'],rtol=0,atol=1e-12),'all recorded checkpoint validation scores')
        require(abs(scores[row['selected_checkpoint_index']]-row['selected_validation_mse'])<1e-12,'selected validation score')
        require(np.allclose(frozen,[h['validation_mse'] for h in row['frozen_head_grid']],rtol=0,atol=1e-12),'all recorded frozen-head validation scores')
        require(row['selected_step']==CHECKPOINTS[row['selected_checkpoint_index']] and row['selected_frozen_cap']==CAPS[row['selected_frozen_index']],'selected index metadata')
        require(np.array_equal(saved['checkpoint_steps'],CHECKPOINTS),'all declared checkpoints')
        require(saved['training_preupdate_parameters'].shape == saved['training_postupdate_parameters'].shape == (80,121),'all 80 parameter updates retained')
        require(np.array_equal(saved['training_update_status'],np.full(80,2)),'all completed updates are projected')
        require(np.array_equal(saved['training_preupdate_parameters'][0],saved['joint_initial_parameters']),'fixed cap-1000 initialization')
        require(np.array_equal(saved['training_preupdate_parameters'][1:],saved['training_postupdate_parameters'][:-1]),'continuous update history')
        require(np.array_equal(saved['frozen_parameters'][-1],saved['joint_initial_parameters']),'joint initialization does not depend on validation choice')
        for params in saved['training_postupdate_parameters']:
            head_budget(params,scale,1000.)
        for k,step in enumerate(CHECKPOINTS):
            p = saved['checkpoint_parameters'][k]
            expected = saved['joint_initial_parameters'] if step==0 else saved['training_postupdate_parameters'][step-1]
            require(np.array_equal(p,expected),'checkpoint parameter history')
            for label in ('train','validation'):
                head_replay(saved['checkpoint_'+label+'_features'][k],saved['checkpoint_'+label+'_predictions'][k],p,center,scale,1000.)
                fit_heads += 1
        for k,cap in enumerate(CAPS):
            for label in ('train','validation'):
                head_replay(saved['initial_'+label+'_features'],saved['frozen_'+label+'_predictions'][k],saved['frozen_parameters'][k],center,scale,cap)
                fit_heads += 1
        target = train['target'].astype(float)
        objectives = .5*np.mean((saved['training_preupdate_predictions'].astype(float)-target[None,:])**2,axis=1)+.5*.001*np.sum(saved['training_preupdate_parameters'][:,SLICES['readout']].astype(float)**2,axis=1)
        objective_error = max(objective_error,float(np.max(abs(objectives-saved['training_objectives'])/(1+abs(objectives)))))
        candidates[(row['seed'],row['arm'])] = (row,saved)
    require(set(candidate_seal['files'])==expected_candidate_files,'exact candidate/data/failure artifact closure')
    conditions = ('id','amplitude','timing','noise','half_step','quarter_step')
    expected_rows = {(p,s,a,k,c) for p in TEST_SEEDS for s,a in candidates
                     for k in ('joint','frozen') for c in conditions}
    actual_rows = [(r['population'],r['seed'],r['arm'],r['predictor'],r['condition']) for r in evaluation['rows']]
    require(len(actual_rows)==len(set(actual_rows)) and set(actual_rows)==expected_rows,'complete unique evaluation Cartesian product')
    expected_evaluation_files = {f'evaluation_population_{p}.npz' for p in TEST_SEEDS} | {f'evaluation_views_{p}.npz' for p in TEST_SEEDS} | {f'evaluation_{p}_{s}_{a}_{k}.npz' for p in TEST_SEEDS for s,a in candidates for k in ('joint','frozen')}
    require(set(evaluation['files_sha256'])==expected_evaluation_files,'exact evaluation artifact closure')
    observed_views = {}
    for p in TEST_SEEDS:
        population_file = np.load(output/f'evaluation_population_{p}.npz',allow_pickle=False)
        population_semantics(population_file)
        archived_views = np.load(output/f'evaluation_views_{p}.npz',allow_pickle=False)
        require(set(archived_views.files)=={c+'__'+k for c in conditions for k in ('inputs','target','dt')},'all input views archived')
        base = population_file['inputs']
        for c in conditions:
            x,y,dt = (archived_views[c+'__'+k] for k in ('inputs','target','dt'))
            factor = 2 if c=='half_step' else 4 if c=='quarter_step' else 1
            require(x.shape==(len(y),40*factor,5) and float(dt)==.025/factor and np.isfinite(x).all(),'view horizon and arithmetic')
            if c in ('id','half_step','quarter_step'):
                require(np.array_equal(x,np.repeat(base,factor,axis=1)),'same waveform under mesh refinement')
            elif c=='amplitude':
                expected=base.copy()
                expected[:,:,(0,2)]*=1.5
                require(np.array_equal(x,expected),'amplitude-only transformed values')
            elif c=='noise':
                require(np.array_equal(x[:,:,(1,3,4)],base[:,:,(1,3,4)]),'noise preserves masks and query')
            elif c=='timing':
                ticks=np.arange(40)[None,:]
                for mask_channel,value_channel,lo,hi,latent in ((1,0,0,4,'a'),(3,2,12,24,'b')):
                    mask=x[:,:,mask_channel]
                    start=mask.argmax(1)
                    exact=(ticks>=start[:,None])&(ticks<start[:,None]+4)
                    require(np.all((start>=lo)&(start<=hi)) and np.array_equal(mask,exact),'shifted message masks')
                    require(np.array_equal(x[:,:,value_channel],exact*population_file[latent][:,None]),'shifted content unchanged')
                start=(x[:,:,4]!=0).argmax(1)
                require(np.all((start>=29)&(start<=35)) and np.array_equal(x[:,:,4],(ticks>=start[:,None])*population_file['query'][:,None]),'shifted query')
            require(np.array_equal(y,(1.5*population_file['target'] if c=='amplitude' else population_file['target'])),'view target consistency')
            observed_views[p,c]=y
    for row in evaluation['rows']:
        candidate,saved = candidates[(row['seed'],row['arm'])]
        record = np.load(output/f'evaluation_{row["population"]}_{row["seed"]}_{row["arm"]}_{row["predictor"]}.npz',allow_pickle=False)
        require(set(record.files)=={c+'__'+k for c in conditions for k in ('prediction','features','final_state','target')},'exact prediction archive key set')
        prefix = row['condition']+'__'
        pred,features,target = (record[prefix+k] for k in ('prediction','features','target'))
        params = (saved['checkpoint_parameters'][candidate['selected_checkpoint_index']] if row['predictor']=='joint'
                  else saved['frozen_parameters'][candidate['selected_frozen_index']])
        cap = 1000. if row['predictor']=='joint' else candidate['selected_frozen_cap']
        head_replay(features,pred,params,saved['center'],saved['scale'],cap)
        require(np.array_equal(target,observed_views[row['population'],row['condition']]),'saved prediction uses observable target')
        loss_error = max(loss_error,abs(mse(pred,target)-row['mse']))
        require(abs(row['zero_mse']-float(np.mean(target.astype(float)**2)))<1e-12 and abs(row['nmse']-row['mse']/row['zero_mse'])<1e-12,'all reported losses')
        checked += 1
    report = {'checked_evaluation_rows':checked,'head_replay_max_scaled_error':replay_error,
              'loss_recalculation_max_error':loss_error,'selection_errors':selection_errors,
              'checked_fit_head_rows':fit_heads,'max_fp32_rounding_envelope_fraction':rounding_fraction,
              'training_objective_max_scaled_rounding_error':objective_error,
              'independent_hidden_dynamics_reimplementation':False,
              'all_pass':checked==evaluation['actual_rows'] and replay_error<1e-3 and loss_error<1e-12 and selection_errors==0 and objective_error<1e-5}
    return report

