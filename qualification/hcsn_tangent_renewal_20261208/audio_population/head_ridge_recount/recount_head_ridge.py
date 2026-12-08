"""Read-only recount of fixed-hidden ridge artifacts; never solve or run a model."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from threadpoolctl import threadpool_limits

SEEDS=(271,577,911)
CANDIDATES=('initial_hidden','stage2_hidden')
PANELS=('old_cal','new_cal','old_dev','new_dev')
HEAD=('head_weight','head_bias')
THETA_SHAPES={'encoder_weight':(16,6),'encoder_bias':(6,),
    'time_raw':(12,),'baseline_raw':(12,),'self_raw':(12,),'boundary_raw':(6,6),
    'head_weight':(12,10),'head_bias':(10,)}
PROTOCOL_SHA256='8189a29fd6ae44e1ed6cf4e43b10fada795bff2b4b56c4d18c37403f05fdf6e8'
SOURCE_MANIFEST_SHA256='68f86fb9882691073d297c41ff86a52b383b1db35295c25559071cd313f1fa78'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path,allow_pickle=False) as archive:return {key:archive[key].copy() for key in archive.files}


def array_sha(value):
    tag=json.dumps({'dtype':value.dtype.str,'shape':list(value.shape)},sort_keys=True).encode()
    return hashlib.sha256(tag+b'\0'+value.tobytes(order='C')).hexdigest()


def recount(qualification,data,directory,expected_source,protocol):
    checks=[];errors=[]
    def check(name,value):
        checks.append({'check':name,'passed':bool(value)})
        if not value:raise AssertionError(name)
    def same(name,a,b,limit=2e-10):
        a=np.asarray(a);b=np.asarray(b)
        if a.shape!=b.shape:check(name+'.shape',False)
        e=float(np.max(np.abs(a-b)/(1+np.abs(b)))) if a.size else 0.
        errors.append({'check':name,'scaled_error':e});check(name,np.isfinite(e) and e<=limit)
    run=read(directory/'RUN_MANIFEST.json');seed=run['seed'];check('fixed_seed',seed in SEEDS)
    result=read(directory/'RESULTS.json');seal=read(directory/'FIT_SEAL.json')
    check('no_failure_receipt_in_completed_run',not (directory/'FAILURE.json').exists())
    check('all_record_seed_ids',result['seed']==seal['seed']==seed)
    check('candidate_order',run['candidate_order']==list(CANDIDATES))
    home=qualification/'audio_population/head_ridge_diagnostic'
    check('protocol_content',run['protocol_sha256']==result['protocol_sha256']==sha(home/'PROTOCOL.json'))
    check('source_manifest_content',run['source_manifest_sha256']==result['source_manifest_sha256']==sha(home/'SOURCE_MANIFEST.json'))
    check('executed_source_map',run['source_roles']==expected_source)
    for role in ('legacy_source_sha256','backend_source_sha256','extra_source_sha256'):
        for name,identity in expected_source[role].items():check('source:'+name,sha(qualification/name)==identity)
    for name,identity in protocol['frozen_reference']['record_sha256'].items():check('prior:'+name,sha(home/name)==identity)
    check('input_role_map',run['input_sha256']==protocol['input_sha256'])
    check('two_candidate_seal',set(seal['checkpoints'])==set(CANDIDATES) and seal['development_panels_decoded']==[])
    check('posthoc_scope',seal['development_previously_seen'] is True)
    sealed_names={'RUN_MANIFEST.json','NORMALIZATION.npz','MODEL_STATIC.npz'}
    sealed_names.update(prefix+candidate+suffix for candidate in CANDIDATES
        for prefix,suffix in [('BASE_','.npz'),('RIDGE_','.npz'),('RIDGE_','.json'),('CAL_FEATURES_','.npz')])
    check('complete_sealed_file_roles',set(seal['sealed_file_sha256'])==sealed_names)
    check('seal_hash',result['fit_seal_sha256']==sha(directory/'FIT_SEAL.json'))
    for name,identity in seal['sealed_file_sha256'].items():check('sealed:'+name,sha(directory/name)==identity)
    for candidate,identity in seal['checkpoints'].items():check('sealed_checkpoint:'+candidate,sha(directory/'checkpoints'/(candidate+'.npz'))==identity)
    check('static_model_content',sha(directory/'MODEL_STATIC.npz')==run['static_model_sha256'])
    check('decoded_dev_order',result['development_panels_decoded']==['old_dev','new_dev'])
    check('complete_result_candidates',set(result['ridge'])==set(result['metrics'])==set(result['meshes'])==set(CANDIDATES))
    expected_predictions={'predictions/'+candidate+'_'+panel+'.npz' for candidate in CANDIDATES for panel in PANELS}
    check('complete_prediction_roles',set(result['prediction_sha256'])==expected_predictions)
    check('single_thread_execution',all(pool['num_threads']==1 for pool in run['environment']['threadpools']))
    panel_data={}
    for name in PANELS:
        check('input:'+name,sha(data/(name+'.npz'))==protocol['input_sha256'][name+'.npz'])
        panel_data[name]=arrays(data/(name+'.npz'))
        check('fixed_input_fields:'+name,set(panel_data[name])=={'x','y','speaker','record'})
        check('input_count:'+name,len(panel_data[name]['y'])==protocol['data']['expected_examples'][name])
        check('input_shape:'+name,panel_data[name]['x'].shape==(len(panel_data[name]['y']),6,16))
        check('input_labels:'+name,panel_data[name]['y'].dtype.kind in 'iu' and np.all((panel_data[name]['y']>=0)&(panel_data[name]['y']<10)))
    compiled=read(directory/'COMPILATION.json');native=directory.parent/'native/kernels.so'
    check('native_bytes',sha(native)==compiled['library_sha256']==run['compiler']['library_sha256'])
    check('native_compiler_receipt',compiled==run['compiler'] and compiled['success'] is True)
    check('native_original_compiler_receipt',sha(directory/'COMPILATION.json')==sha(directory.parent/'native/COMPILATION.json'))
    check('native_output_identity',compiled['native_output_sha256']==compiled['library_sha256'] and compiled['library_bytes']==native.stat().st_size)
    check('compiler_flags',compiled['flags']==protocol['backend']['flags'])
    check('compiler_C_source',compiled['source_sha256']==protocol['backend']['source_sha256']['theory/population_acceleration/kernels.c'])
    prior=home/'reference_records'/('seed_'+str(seed));prior_fit=read(prior/'FIT.json')
    prior_manifest=read(prior/'RUN_MANIFEST.json');prior_seal=read(prior/'FIT_SEAL.json');prior_result=read(prior/'RESULTS.json')
    check('prior_seed_chain',prior_manifest['seed']==prior_seal['seed']==prior_result['seed']==seed)
    check('prior_identity_chain',prior_manifest['source_manifest_sha256']==protocol['frozen_reference']['stage_two_source_manifest_sha256']
        and prior_manifest['protocol_sha256']==protocol['frozen_reference']['stage_two_protocol_sha256'])
    check('prior_seal_chain',prior_seal['run_manifest_sha256']==sha(prior/'RUN_MANIFEST.json')
        and prior_result['fit_seal_sha256']==sha(prior/'FIT_SEAL.json')
        and prior_seal['fit_records']['compiled_population']==sha(prior/'FIT.json')
        and prior_seal['checkpoints']['compiled_population']==sha(prior/'checkpoint.npz')
        and prior_seal['normalization_sha256']==sha(prior/'NORMALIZATION.npz'))
    inherited=run['prior_costs']
    check('result_prior_costs',result['prior_costs']==inherited)
    check('stage2_actual_fit_cost',inherited['stage2_actual_fit_cpu']==prior_fit['actual_fit_cpu'])
    check('stage2_full_cost',inherited['stage2_full_workflow']==read(prior/'FULL_CLOCK.json'))
    check('stage1_development_cost',inherited['earlier_stage1_development_workflow']==read(prior/'STAGE_ONE_FULL_CLOCK.json'))
    check('prior_interpretation',inherited['interpretation']==protocol['cost_scope'])
    check('inherited_checkpoint_bytes',sha(directory/'BASE_stage2_hidden.npz')==sha(prior/'checkpoint.npz'))
    check('normalizer_bytes',sha(directory/'NORMALIZATION.npz')==sha(prior/'NORMALIZATION.npz')==run['normalization_sha256'])
    norm=arrays(directory/'NORMALIZATION.npz');raw=np.concatenate([panel_data[k]['x'] for k in PANELS[:2]]).astype(float)
    same('input_normalization_mean',norm['mean'],raw.mean(axis=(0,1)),1e-13)
    same('input_normalization_scale',norm['scale'],np.maximum(raw.std(axis=(0,1)),1e-6),1e-13)
    labels=np.concatenate([panel_data[k]['y'] for k in PANELS[:2]])
    outcomes={}
    for candidate in CANDIDATES:
        checkpoint=directory/'checkpoints'/(candidate+'.npz')
        check(candidate+'.checkpoint_hash',sha(checkpoint)==seal['checkpoints'][candidate])
        base=arrays(directory/('BASE_'+candidate+'.npz'));theta=arrays(checkpoint)
        check(candidate+'.base_hash',sha(directory/('BASE_'+candidate+'.npz'))==run['base_theta_sha256'][candidate])
        check(candidate+'.parameter_groups',set(base)==set(theta)==set(THETA_SHAPES) and sum(v.size for v in theta.values())==304)
        for key,shape in THETA_SHAPES.items():
            check(candidate+'.parameter_contract:'+key,base[key].dtype==theta[key].dtype==np.float64 and base[key].shape==theta[key].shape==shape
                and np.isfinite(base[key]).all() and np.isfinite(theta[key]).all())
        hidden=[k for k in base if k not in HEAD]
        check(candidate+'.174_hidden_slots',sum(base[k].size for k in hidden)==174)
        for key in hidden:check(candidate+'.hidden:'+key,array_sha(base[key])==array_sha(theta[key]))
        record=read(directory/('RIDGE_'+candidate+'.json'));solution=arrays(directory/('RIDGE_'+candidate+'.npz'))
        check(candidate+'.ridge_record',record==result['ridge'][candidate])
        identity=record['parameter_identity'];summary=record['ridge']
        hidden_shas={key:array_sha(base[key]) for key in hidden}
        check(candidate+'.recorded_hidden_identity',identity['hidden_sha256_before']==hidden_shas==identity['hidden_sha256_after'])
        check(candidate+'.recorded_head_identity',identity['source_head_sha256']=={k:array_sha(base[k]) for k in HEAD}
              and identity['new_head_sha256']=={k:array_sha(theta[k]) for k in HEAD})
        check(candidate+'.head_slot_count',identity['head_slots_written']==130 and identity['hidden_slots_unchanged']==174)
        check(candidate+'.hidden_unchanged_flag',identity['hidden_unchanged'] is True)
        changed=sum(int(np.count_nonzero(base[k]!=theta[k])) for k in HEAD)
        check(candidate+'.head_changed_count',identity['head_slots_numerically_changed']==changed)
        feature_archive=arrays(directory/('CAL_FEATURES_'+candidate+'.npz'))
        features=np.concatenate([feature_archive[name] for name in PANELS[:2]])
        check(candidate+'.cal_feature_roles',set(feature_archive)==set(PANELS[:2]))
        check(candidate+'.cal_feature_shape',features.shape==(len(labels),12) and np.isfinite(features).all())
        mean=features.mean(axis=0);std=features.std(axis=0);scale=np.maximum(std,1e-8)
        target=np.eye(10)[labels];target_mean=target.mean(axis=0);z=(features-mean)/scale
        check(candidate+'.fixed_ridge_constants',summary['examples']==len(labels) and summary['regularization']==.001 and summary['feature_std_floor']==1e-8)
        check(candidate+'.floor_components',summary['floored_components']==np.flatnonzero(std<1e-8).tolist())
        for key,value in [('feature_mean',mean),('feature_std',std),('feature_scale',scale),('target_mean',target_mean)]:
            same(candidate+'.'+key,solution[key],value,2e-13)
            same(candidate+'.summary_'+key,summary[key],value,2e-13)
        A=solution['standardized_weight'];gram=z.T@z/len(z)+.001*np.eye(12);rhs=z.T@(target-target_mean)/len(z)
        same(candidate+'.regularized_gram',solution['regularized_gram'],gram)
        same(candidate+'.ridge_rhs',solution['right_hand_side'],rhs)
        residual=float(np.max(np.abs(gram@A-rhs))/(1+np.max(np.abs(rhs))))
        check(candidate+'.unique_solution_residual',residual<=1e-10)
        same(candidate+'.stored_residual',summary['normal_equation_scaled_residual'],residual)
        same(candidate+'.head_fold_weight',theta['head_weight'],A/scale[:,None])
        same(candidate+'.head_fold_bias',theta['head_bias'],target_mean-mean@theta['head_weight'])
        same(candidate+'.solution_head_weight',solution['head_weight'],theta['head_weight'])
        same(candidate+'.solution_head_bias',solution['head_bias'],theta['head_bias'])
        cal_fold=float(np.max(np.abs(features@theta['head_weight']+theta['head_bias']-(z@A+target_mean))/(1+np.abs(z@A+target_mean))))
        same(candidate+'.reported_cal_fold_error',summary['fold_max_scaled_error'],cal_fold)
        check(candidate+'.cal_fold_gate',cal_fold<=protocol['numerical_checks']['fold_max_scaled_error'])
        mse=float(np.sum((z@A-(target-target_mean))**2)/len(z));penalty=float(.001*np.sum(A*A))
        same(candidate+'.ridge_mse',summary['calibration_squared_error_per_example'],mse)
        same(candidate+'.ridge_penalty',summary['ridge_penalty'],penalty)
        same(candidate+'.ridge_objective',summary['ridge_objective'],mse+penalty)
        eigenvalues=np.linalg.eigvalsh(gram)
        same(candidate+'.gram_eigenvalues',summary['regularized_gram_eigenvalues'],eigenvalues)
        same(candidate+'.gram_condition',summary['regularized_gram_condition_number'],eigenvalues[-1]/eigenvalues[0],2e-9)
        check(candidate+'.regularized_gram_positive',eigenvalues[0]>=.001-1e-12 and eigenvalues[-1]/eigenvalues[0]<=12001+1e-6)
        for field,value in [('head_weight_frobenius_norm',np.linalg.norm(theta['head_weight'])),
                ('head_weight_operator_norm',np.linalg.norm(theta['head_weight'],ord=2)),('head_bias_norm',np.linalg.norm(theta['head_bias']))]:
            same(candidate+'.'+field,summary[field],value)
        for field,matrix in [('raw_centered_spectrum',features-mean),('standardized_spectrum',z)]:
            singular=np.linalg.svd(matrix,compute_uv=False)
            same(candidate+'.'+field,summary[field]['singular_values'],singular)
            energy=singular**2;total=float(energy.sum());nonzero=energy[energy>0]
            effective=float(np.exp(-np.sum((nonzero/total)*np.log(nonzero/total)))) if total else 0.
            tolerance=np.finfo(float).eps*max(matrix.shape)*float(singular[0])
            same(candidate+'.'+field+'.rank_tolerance',summary[field]['rank_tolerance'],tolerance)
            check(candidate+'.'+field+'.rank',summary[field]['numerical_rank']==int(np.count_nonzero(singular>tolerance)))
            same(candidate+'.'+field+'.effective_rank',summary[field]['energy_effective_rank'],effective)
            if singular[-1]>0:same(candidate+'.'+field+'.condition',summary[field]['condition_number'],singular[0]/singular[-1],2e-8)
            else:check(candidate+'.'+field+'.condition',summary[field]['condition_number'] is None)
        outcomes[candidate]={}
        check(candidate+'.complete_panels',set(result['metrics'][candidate])==set(PANELS))
        for name in PANELS:
            relative='predictions/'+candidate+'_'+name+'.npz';prediction=arrays(directory/relative)
            check(candidate+'.prediction_hash:'+name,sha(directory/relative)==result['prediction_sha256'][relative])
            for key in ('y','speaker','record'):check(candidate+'.'+name+'.'+key,np.array_equal(prediction[key],panel_data[name][key]))
            F=prediction['features'];logits=prediction['logits'];y=prediction['y']
            check(candidate+'.prediction_fields:'+name,set(prediction)=={'features','logits','y','speaker','record'})
            check(candidate+'.prediction_shapes:'+name,F.shape==(len(y),12) and logits.shape==(len(y),10) and np.isfinite(F).all() and np.isfinite(logits).all())
            same(candidate+'.logits:'+name,logits,F@theta['head_weight']+theta['head_bias'])
            standard=(F-mean)/scale@A+target_mean
            fold=float(np.max(np.abs(logits-standard)/(1+np.abs(standard))))
            check(candidate+'.score_fold:'+name,fold<=1e-9)
            if name.endswith('_cal'):same(candidate+'.cached_features:'+name,F,feature_archive[name],0.)
            shifted=logits-logits.max(axis=1,keepdims=True)
            ce=float(np.mean(np.log(np.exp(shifted).sum(axis=1))-shifted[np.arange(len(y)),y]))
            accuracy=float(np.count_nonzero(logits.argmax(axis=1)==y)/len(y))
            squared=float(np.sum((logits-np.eye(10)[y])**2)/len(y))
            metric=result['metrics'][candidate][name]
            check(candidate+'.metric_examples:'+name,metric['examples']==len(y))
            for key,value in [('accuracy',accuracy),('cross_entropy',ce),('onehot_squared_error_per_example',squared),('fold_max_scaled_error',fold)]:
                same(candidate+'.metric:'+name+':'+key,metric[key],value)
            check(candidate+'.cal_cache_scope:'+name,metric['features_reused_from_calibration']==name.endswith('_cal'))
            check(candidate+'.recorded_population_gate:'+name,0<=metric['maximum_population_mass_drift']<=protocol['numerical_checks']['maximum_mass_drift']
                and metric['minimum_population_mass']>=protocol['numerical_checks']['minimum_mass'])
            outcomes[candidate][name]={'accuracy':accuracy,'correct':int(np.count_nonzero(logits.argmax(axis=1)==y)),
                'examples':len(y),'cross_entropy':ce,'onehot_squared_error_per_example':squared,'fold_error':fold}
        mesh=result['meshes'][candidate];limit=protocol['numerical_checks']['fixed_mesh']['limits']
        gate=(mesh['relative_total_emission_l2']<=limit['relative_total_emission_l2_max']
            and mesh['max_boundary_absolute_difference']<=limit['max_boundary_absolute_difference']
            and mesh['normalized_channel_feature_rms_difference']<=limit['normalized_channel_feature_rms_difference_max']
            and mesh['maximum_mass_drift']<=limit['maximum_mass_drift'] and mesh['minimum_mass']>=limit['minimum_mass'])
        check(candidate+'.mesh_record_gate',mesh['passed']==gate)
        bound=float(np.sqrt(12/10)*mesh['normalized_channel_feature_rms_difference']*np.linalg.norm(theta['head_weight'],ord=2))
        same(candidate+'.mesh_head_amplification_bound',mesh['logit_rms_feature_operator_bound'],bound)
        check(candidate+'.mesh_fixed_examples',mesh['examples']==16 and 0<=mesh['argmax_disagreements']<=16)
        check(candidate+'.mesh_exact_arithmetic_bound_with_float_slack',mesh['logit_rms_difference']<=bound+1e-8*(1+bound))
    check('complete_scoring_progress',read(directory/'SCORING_PROGRESS.json')=={'metrics':result['metrics'],'prediction_sha256':result['prediction_sha256']})
    check('complete_mesh_progress',read(directory/'MESH_PROGRESS.json')==result['meshes'])
    phases=read(directory/'PHASE_CLOCKS.json');full=read(directory/'FULL_CLOCK.json')
    check('phase_clock_completed',all(p['complete'] for p in phases))
    check('result_phase_prefix',result['phase_clocks']==phases[:-1])
    check('final_phase_identity',phases[-1]['phase']=='final_identity_and_result_serialization')
    expected_phases=[('role_validation',None,None),('fresh_compilation_and_loading',None,None),('calibration_preparation',None,None)]
    for candidate in CANDIDATES:
        expected_phases.extend([('calibration_feature_construction',candidate,panel) for panel in PANELS[:2]])
        expected_phases.extend([('ridge_solve_and_fold',candidate,None),('candidate_serialization',candidate,None)])
    expected_phases.append(('two_candidate_seal',None,None))
    for panel in PANELS:
        if panel.endswith('_dev'):expected_phases.append(('development_decode',None,panel))
        for candidate in CANDIDATES:
            if panel.endswith('_dev'):expected_phases.append(('development_feature_construction',candidate,panel))
            expected_phases.append(('head_scoring_and_prediction_serialization',candidate,panel))
    expected_phases.extend([('fixed_calibration_mesh_diagnostic',candidate,None) for candidate in CANDIDATES])
    expected_phases.append(('final_identity_and_result_serialization',None,None))
    check('complete_phase_order',[(p['phase'],p['candidate'],p['panel']) for p in phases]==expected_phases)
    for index,p in enumerate(phases):
        check('phase_finite_nonnegative:'+str(index),all(np.isfinite(p[k]) and p[k]>=0 for k in ('parent_cpu','children_cpu','total_cpu','wall')))
        same('phase_cpu_sum:'+str(index),p['total_cpu'],p['parent_cpu']+p['children_cpu'])
    for candidate in CANDIDATES:
        check(candidate+'.one_solve_phase',sum(p['phase']=='ridge_solve_and_fold' and p['candidate']==candidate for p in phases)==1)
        check(candidate+'.one_mesh_phase',sum(p['phase']=='fixed_calibration_mesh_diagnostic' and p['candidate']==candidate for p in phases)==1)
    for name in PANELS[2:]:check(name+'.one_decode_phase',sum(p['phase']=='development_decode' and p['panel']==name for p in phases)==1)
    same('full_cpu_sum',full['total_cpu'],full['parent_cpu']+full['children_cpu'])
    check('full_clock_success',full['status']=='complete')
    check('phase_cpu_within_full',sum(p['total_cpu'] for p in phases)<=full['total_cpu']+1e-6)
    check('phase_wall_within_full',sum(p['wall'] for p in phases)<=full['wall']+1e-6)
    compile_phase=next(p for p in phases if p['phase']=='fresh_compilation_and_loading')
    check('compiler_child_cpu_included',compiled['clock']['children_cpu']<=compile_phase['children_cpu']+1e-6<=full['children_cpu']+2e-6)
    phase_subtotals={}
    for candidate in (*CANDIDATES,'shared'):
        chosen=[p for p in phases if (p['candidate']==candidate if candidate!='shared' else p['candidate'] is None)]
        phase_subtotals[candidate]={k:sum(p[k] for p in chosen) for k in ('parent_cpu','children_cpu','total_cpu','wall')}
    return {'seed':seed,'all_checks_passed':True,'check_count':len(checks),'checks':checks,'numeric_recounts':errors,
        'maximum_scaled_recount_error':max(e['scaled_error'] for e in errors),'metrics':outcomes,
        'meshes_from_recorded_values_only':result['meshes'],'full_clock':full,'phase_clocks':phases,'phase_subtotals':phase_subtotals,'prior_costs':inherited,
        'ridge_diagnostics_from_saved_cal_features':result['ridge'],
        'artifact_identities':{'RESULTS.json':sha(directory/'RESULTS.json'),'FIT_SEAL.json':sha(directory/'FIT_SEAL.json'),
            'RUN_MANIFEST.json':sha(directory/'RUN_MANIFEST.json'),'native/kernels.so':sha(native)}}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--qualification',type=Path,required=True)
    parser.add_argument('--data',type=Path,required=True);parser.add_argument('--runs',type=Path,nargs='+',required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--allow-incomplete',action='store_true')
    a=parser.parse_args()
    if a.output.exists():raise FileExistsError('New independent recount output required.')
    cpu,wall=time.process_time(),time.perf_counter()
    home=a.qualification/'audio_population/head_ridge_diagnostic'
    if sha(home/'PROTOCOL.json')!=PROTOCOL_SHA256 or sha(home/'SOURCE_MANIFEST.json')!=SOURCE_MANIFEST_SHA256:
        raise ValueError('The fixed diagnostic protocol or composite source identity changed.')
    protocol=read(home/'PROTOCOL.json');source=read(home/'SOURCE_MANIFEST.json')
    with threadpool_limits(limits=1):runs=[recount(a.qualification,a.data,path,source,protocol) for path in a.runs]
    seeds=[row['seed'] for row in runs]
    if len(set(seeds))!=len(seeds):raise ValueError('Duplicate seed artifacts.')
    if not a.allow_incomplete and set(seeds)!=set(SEEDS):raise ValueError('All three frozen seeds required for final recount.')
    report={'scope':'Read-only source/native/seal/array/statistic recount. No ridge solution recomputation, forward model, mesh/BVP replay, optimizer or new dataset/test access.',
        'recount_source_sha256':sha(Path(__file__)),'source_manifest_sha256':sha(home/'SOURCE_MANIFEST.json'),
        'protocol_sha256':sha(home/'PROTOCOL.json'),'seeds':seeds,'all_three_present':set(seeds)==set(SEEDS),
        'runs':runs,'all_checks_passed':all(r['all_checks_passed'] for r in runs),
        'check_count':sum(r['check_count'] for r in runs),'maximum_scaled_recount_error':max(r['maximum_scaled_recount_error'] for r in runs),
        'limitations':['This tool checks complete retained scientific artifacts; a missing RESULTS or scientific FAILURE is not a completed diagnostic.',
            'No forward population trajectory or static initial law is recomputed; their constructor/feature provenance rests on the frozen producer identity and independent source reviews.',
            'Seal-before-development order is supported by the exact phase sequence and reviewed producer, not an independent wall timestamp witness.',
            'Feature matrix singular values and regularized Gram eigenvalues are descriptive recalculations, never a second ridge solve or head selection.',
            'Stored mesh statistics are recounted algebraically; no refined-grid trajectory is rerun.',
            'Candidate phase subtotals exclude shared work and unassigned gaps. Full new workflow and earlier training costs remain separately reported.'],
        'recount_clock':{'cpu_seconds_after_imports':time.process_time()-cpu,'wall_seconds_after_imports':time.perf_counter()-wall}}
    with a.output.open('x') as handle:handle.write(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'seeds':seeds,'all_checks_passed':True,'checks':report['check_count'],'output_sha256':sha(a.output)}))


if __name__=='__main__':main()
