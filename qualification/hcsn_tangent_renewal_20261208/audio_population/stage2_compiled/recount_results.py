"""Independent post-run recount, not part of either fitted source manifest.

Read already prescribed cal/dev labels and original archived predictions only.
Verify the actual native binary from the original artifact beside scientific/.
Never compile, optimize, select a checkpoint, or read a historical test split.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
AUDIO=HERE.parent
QUALIFICATION=AUDIO.parent


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cross_entropy(logits,y):
    maximum=np.max(logits,axis=1)
    logsum=maximum+np.log(np.sum(np.exp(logits-maximum[:,None]),axis=1))
    return float(np.mean(logsum-logits[np.arange(len(y)),y]))


def require(condition,message):
    if not condition:raise AssertionError(message)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--runs',type=Path,nargs='+',required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--allow-incomplete',action='store_true');a=parser.parse_args()
    if a.output.exists():raise FileExistsError('Independent recount output must be a new path.')
    protocol=json.loads((HERE/'TRAINING_PROTOCOL.json').read_text())
    composite=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    original=json.loads((AUDIO/'TRAINING_PROTOCOL.json').read_text())
    checks=0;metric_error=0.;panels={};runs=[];seeds=[]
    for group in ('legacy_source_sha256','extra_source_sha256'):
        for name,expected in composite[group].items():
            require(sha(QUALIFICATION/name)==expected,'Actual source/evidence role mismatch: '+name);checks+=1
    require(sha(AUDIO/'SOURCE_MANIFEST.json')==composite['legacy_source_manifest_sha256'],'Legacy manifest changed.')
    require(sha(HERE/'TRAINING_PROTOCOL.json')==composite['protocol_sha256'],'Composite protocol changed.')
    require(protocol['input_sha256']==original['input_sha256'],'Original input roles changed.');checks+=3
    for filename,expected in protocol['input_sha256'].items():
        require(sha(a.data/filename)==expected,'Input byte identity mismatch: '+filename)
        with np.load(a.data/filename,allow_pickle=False) as data:
            panels[Path(filename).stem]={name:data[name].copy() for name in ('y','speaker','record')}
        checks+=1
    # Construct the unchanged seeded parameter initializer only. No model
    # forward or fit is called; counts are independently checked from theta.
    sys.path.insert(0,str(AUDIO))
    from population_audio import PopulationAudio
    for directory in a.runs:
        result=json.loads((directory/'RESULTS.json').read_text())
        manifest=json.loads((directory/'RUN_MANIFEST.json').read_text())
        seal=json.loads((directory/'FIT_SEAL.json').read_text())
        fit=json.loads((directory/'compiled_population_FIT.json').read_text())
        compile_record=json.loads((directory/'COMPILATION.json').read_text())
        clock=json.loads((directory/'FULL_CLOCK.json').read_text())
        seed=result['seed'];require(seed in protocol['seeds'] and seed not in seeds,'Unexpected or duplicate seed.')
        seeds.append(seed);require(manifest['seed']==seed==seal['seed'],'Mixed-seed science records.')
        for record in (result,manifest):
            require(record['protocol_sha256']==sha(HERE/'TRAINING_PROTOCOL.json'),'Actual protocol identity differs.')
            require(record['source_manifest_sha256']==sha(HERE/'SOURCE_MANIFEST.json'),'Composite execution identity differs.')
        for group in ('legacy_source_sha256','extra_source_sha256'):
            require(manifest[group]==composite[group],'Actual executed source role map differs: '+group)
        require(manifest['legacy_source_manifest_sha256']==sha(AUDIO/'SOURCE_MANIFEST.json'),'Executed legacy manifest differs.')
        require(manifest['input_sha256']==protocol['input_sha256'],'Executed data role map differs.')
        require(manifest['arm_order']==['compiled_population'],'Unexpected extra fitted arm.')
        require(manifest['declared_substitutions']==protocol['declared_implementation_change']['substitutions'],
                'Backend substitution map differs.')
        require(sha(directory/'RUN_MANIFEST.json')==seal['run_manifest_sha256'],'Run manifest changed after seal.')
        require(sha(directory/'FIT_SEAL.json')==result['fit_seal_sha256'],'Result seal differs.')
        require(seal['development_arrays_decoded'] is False and seal['development_data_previously_seen_in_stage_one'] is True,
                'Unexpected seal or prior-knowledge statement.')
        checks+=15
        require(compile_record==manifest['compiler'],'Compiler record differs from executed manifest.')
        native=directory.parent/'native/kernels.so'
        require(sha(native)==compile_record['library_sha256']==seal['native_library_sha256'],'Actual native binary differs.')
        require(native.stat().st_size==compile_record['library_bytes'],'Native binary size differs.')
        require(compile_record['source_sha256']==composite['extra_source_sha256']['theory/population_acceleration/kernels.c'],
                'Compiled C source identity differs.')
        require(compile_record['flags']==['-O3','-std=c11','-fPIC','-shared','-fno-fast-math','-ffp-contract=off'],
                'Compiler flags differ.')
        require(compile_record['returncode']==0,'Compiler did not succeed.')
        gates=json.loads((directory/'BACKEND_GATES.json').read_text())
        require(gates['passed'] is True,'Pre-fit backend gate was not satisfied.')
        require(sha(directory/'BACKEND_GATES.json')==manifest['backend_gate_sha256']==result['backend_gate_sha256'],
                'Backend gate identity differs.')
        reference_dir=HERE/'reference_records'/('seed_'+str(seed))
        for name,expected in protocol['reference_stage_one']['scientific_records'][str(seed)].items():
            require(sha(reference_dir/name)==expected,'Stage-one reference role differs: '+name);checks+=1
        reference=json.loads((reference_dir/'RESULTS.json').read_text())
        require(sha(reference_dir/'RESULTS.json')==result['reference_results_sha256']==manifest['reference_results_sha256'],
                'Referenced original outcome changed.')
        require(manifest['reference_full_artifact_sha256']==protocol['reference_stage_one']['artifact_sha256'][str(seed)],
                'Original complete artifact identity differs.')
        require(sha(directory/'NORMALIZATION.npz')==seal['normalization_sha256']==sha(reference_dir/'NORMALIZATION.npz'),
                'Original normalizer bytes were not preserved.')
        checks+=11
        require(fit==result['fit']['compiled_population'],'Result fit summary differs.')
        require(sha(directory/'compiled_population_FIT.json')==seal['fit_records']['compiled_population'],
                'Fit summary changed after sealing.')
        checkpoint=directory/'checkpoints/compiled_population.npz'
        require(sha(checkpoint)==seal['checkpoints']['compiled_population'],'Last-admitted checkpoint changed.')
        require(fit['last_committed_update_cpu']<=protocol['fit']['cpu_seconds_per_arm'],'An over-budget update was admitted.')
        require(fit['actual_fit_cpu']>=fit['last_committed_update_cpu'] and fit['updates']>0,'Invalid fit accounting.')
        require(fit['examples_seen']==fit['updates']*protocol['fit']['batch_size'],'Example/update accounting differs.')
        require(fit['fit_completed_without_exception'] is True,'Successful result contains failed fit.')
        require(fit['first_minibatch_indices']==reference['fit']['population']['first_minibatch_indices'],
                'Original first minibatch differs.')
        require(fit['parameter_count']==304,'Model parameter count differs.')
        require(len(fit['discarded_trial_costs'])==fit['over_budget_trials_discarded'],'Discarded-trial count differs.')
        for trial in fit['discarded_trial_costs']:
            require(trial['committed'] is False and trial['trial_cpu']>=0 and
                    trial['trial_completed_elapsed_cpu']>protocol['fit']['cpu_seconds_per_arm'],
                    'Invalid over-budget trial accounting.')
            checks+=1
        initial=PopulationAudio(seed=seed).copy_initial_theta()
        with np.load(checkpoint,allow_pickle=False) as theta:
            require(set(theta.files)==set(initial),'Checkpoint parameter roles differ.')
            changes={};norms={}
            for key,value in initial.items():
                require(theta[key].shape==value.shape and np.isfinite(theta[key]).all(),'Invalid checkpoint array '+key)
                changes[key]=int(np.count_nonzero(theta[key]!=value));norms[key]=float(np.linalg.norm(theta[key]-value))
        require(changes==fit['changed_entries_by_group'],'Independent parameter-change counts differ.')
        require(max(abs(norms[k]-fit['change_l2_by_group'][k]) for k in norms)<2e-12,'Parameter-change norms differ.')
        checks+=14
        metrics={};cal_logits=[];cal_y=[]
        for key in original['evaluation']['panels']:
            path=directory/'predictions'/('compiled_population_'+key+'.npz')
            require(sha(path)==result['prediction_sha256'][path.name],'Prediction identity differs.')
            with np.load(path,allow_pickle=False) as data:
                logits=data['logits'].copy()
                for role in ('y','speaker','record'):
                    require(np.array_equal(data[role],panels[key][role]),'Panel index/label role differs: '+key+'/'+role)
            y=panels[key]['y'];require(logits.shape==(len(y),10) and np.isfinite(logits).all(),'Invalid logits.')
            accuracy=float(np.mean(logits.argmax(axis=1)==y));loss=cross_entropy(logits,y)
            expected=result['metrics']['compiled_population'][key]
            error=max(abs(accuracy-expected['accuracy']),abs(loss-expected['cross_entropy']))
            require(error<=2e-12,'Independent prediction metric differs.');metric_error=max(metric_error,error)
            metrics[key]={'accuracy':accuracy,'cross_entropy':loss,'examples':len(y),
                'speakers':len(np.unique(panels[key]['speaker'])),
                'paired_accuracy_difference_from_stage_one_population':accuracy-reference['metrics']['population'][key]['accuracy']}
            if key in original['data']['fit']:cal_logits.append(logits);cal_y.append(y)
            checks+=6
        first=np.asarray(fit['first_minibatch_indices'],dtype=int)
        first_loss=cross_entropy(np.concatenate(cal_logits)[first],np.concatenate(cal_y)[first])
        error=abs(first_loss-result['metrics']['compiled_population']['fixed_first_minibatch_final_loss'])
        require(error<=2e-12,'Fixed-first-batch final loss differs.');metric_error=max(metric_error,error);checks+=1
        require(clock['status']=='complete','Full workflow did not complete.')
        parent=clock['full_main_parent_cpu_until_receipt_serialization']
        children=clock['full_main_children_cpu_until_receipt_serialization']
        total=clock['full_main_total_cpu_until_receipt_serialization']
        require(abs(total-parent-children)<1e-9,'Compiler descendants missing or double-counted in main total.')
        require(children+1e-9>=compile_record['compiler_child_cpu']>=0,'Compiler-child CPU not represented.')
        require(parent>=fit['actual_fit_cpu']>=0,'Fit CPU exceeds whole parent workflow.')
        require(clock['full_main_wall_until_receipt_serialization']>=fit['actual_fit_wall']>=0,'Invalid full wall accounting.')
        mesh=result['final_population_mesh'];limits=original['gates']['initial_and_final_population_mesh']
        expected_mesh=(mesh['relative_total_emission_l2']<=limits['relative_total_emission_l2_max'] and
            mesh['max_boundary_absolute_difference']<=limits['max_boundary_absolute_difference'] and
            mesh['normalized_channel_feature_rms_difference']<=limits['normalized_channel_feature_rms_difference_max'] and
            mesh['maximum_mass_drift']<=limits['maximum_mass_drift'] and mesh['minimum_mass']>=limits['minimum_mass'])
        require(mesh['passed']==expected_mesh,'Declared final mesh status differs from fixed gate.')
        require(result['initial_gates']['initial_gradient']['passed'] and result['initial_gates']['initial_mesh']['passed'],
                'A failed initial gate admitted fitting.');checks+=7
        runs.append({'seed':seed,'results_sha256':sha(directory/'RESULTS.json'),'native_sha256':sha(native),
            'metrics':metrics,'fit':fit,'independent_parameter_change_counts':changes,
            'fixed_first_minibatch_final_loss':first_loss,'final_population_mesh':mesh,
            'full_clock':clock,'phase_clocks':result['phase_clocks'],'compile':compile_record,
            'stage_one_reference':{'results_sha256':sha(reference_dir/'RESULTS.json'),
                'fit':reference['fit'],'metrics':reference['metrics'],
                'comparison_scope':'Previously measured full four-arm stage one, not contemporaneously rerun baselines.'}})
    complete=sorted(seeds)==sorted(protocol['seeds'])
    require(complete or a.allow_incomplete,'All three fixed seeds are required for the final aggregate.')
    runs.sort(key=lambda r:protocol['seeds'].index(r['seed']))
    aggregate={key:{'accuracy_mean':float(np.mean([r['metrics'][key]['accuracy'] for r in runs])),
        'cross_entropy_mean':float(np.mean([r['metrics'][key]['cross_entropy'] for r in runs])),
        'paired_stage_one_population_accuracy_difference_mean':float(np.mean([
            r['metrics'][key]['paired_accuracy_difference_from_stage_one_population'] for r in runs]))}
        for key in original['evaluation']['panels']}
    record={'scope':'Post-run independent arithmetic/source/native/seal/cost recount. Reads only the predeclared cal/dev labels and already sealed predictions; constructs the original seeded model initializer (including its fixed occupation solve), but performs no temporal forward rollout, compilation, fitting, checkpoint selection or test read.',
        'complete_prespecified_seed_set':complete,'seeds':[r['seed'] for r in runs],'checks':checks,
        'maximum_metric_error':metric_error,'recount_script_sha256':sha(Path(__file__)),
        'protocol_sha256':sha(HERE/'TRAINING_PROTOCOL.json'),'source_manifest_sha256':sha(HERE/'SOURCE_MANIFEST.json'),
        'runs':runs,'aggregate':aggregate,
        'inference_limit':'Exploratory same-development-data follow-up after seeing stage one. Historical reference timings are not contemporaneously randomized. No independent test, statistical significance, all-modal scaling or BP-free training claim.'}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'complete':complete,'seeds':record['seeds'],'checks':checks,
        'maximum_metric_error':metric_error,'aggregate':aggregate},indent=2))


if __name__=='__main__':main()
