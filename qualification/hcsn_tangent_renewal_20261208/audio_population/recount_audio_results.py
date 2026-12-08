"""Independent arithmetic recount of the frozen three-seed audio artifacts.

This post-run analysis is not part of the fitted source bundle. It never fits,
selects a candidate, or loads a test split. It reads only already prescribed
calibration/development labels and archived final prediction arrays.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entropy(logits,labels):
    maximum=np.max(logits,axis=1)
    log_partition=maximum+np.log(np.sum(np.exp(logits-maximum[:,None]),axis=1))
    return float(np.mean(log_partition-logits[np.arange(len(labels)),labels]))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--runs',type=Path,nargs='+',required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--allow-incomplete',action='store_true');a=parser.parse_args()
    if a.output.exists():raise FileExistsError('Use a fresh independent recount path.')
    here=Path(__file__).resolve().parent
    protocol=json.loads((here/'TRAINING_PROTOCOL.json').read_text());expected_protocol=digest(here/'TRAINING_PROTOCOL.json')
    source_manifest=json.loads((here/'SOURCE_MANIFEST.json').read_text())
    expected_source=digest(here/'SOURCE_MANIFEST.json')
    panels={};checks=0;max_error=0.;seen=[];runs=[]
    for filename,expected in protocol['input_sha256'].items():
        if digest(a.data/filename)!=expected:raise AssertionError('Input identity mismatch: '+filename)
        with np.load(a.data/filename,allow_pickle=False) as data:
            panels[Path(filename).stem]={name:data[name].copy() for name in ['y','speaker','record']}
        checks+=1
    for directory in a.runs:
        result=json.loads((directory/'RESULTS.json').read_text())
        manifest=json.loads((directory/'RUN_MANIFEST.json').read_text())
        seal=json.loads((directory/'FIT_SEAL.json').read_text());seed=result['seed']
        if seed not in protocol['seeds'] or seed in seen:raise AssertionError('Unexpected or repeated seed.')
        seen.append(seed)
        if manifest['seed']!=seed or seal['seed']!=seed:raise AssertionError('Mixed-seed receipts.')
        if manifest['protocol_sha256']!=expected_protocol or result['protocol_sha256']!=expected_protocol:
            raise AssertionError('Protocol identity mismatch.')
        if manifest['source_manifest_sha256']!=expected_source:raise AssertionError('Source manifest differs.')
        if manifest['source_sha256']!=source_manifest['source_sha256']:raise AssertionError('Source role identity mismatch.')
        if manifest['input_sha256']!=protocol['input_sha256']:raise AssertionError('Input role identity mismatch.')
        if manifest['arm_order']!=protocol['arm_order'][str(seed)]:raise AssertionError('Arm order differs.')
        if digest(directory/'RUN_MANIFEST.json')!=seal['run_manifest_sha256']:raise AssertionError('Run manifest differs from seal.')
        if digest(directory/'FIT_SEAL.json')!=result['fit_seal_sha256']:raise AssertionError('Candidate seal differs.')
        if digest(directory/'NORMALIZATION.npz')!=seal['normalization_sha256']:raise AssertionError('Normalizer differs.')
        if seal['development_arrays_decoded'] is not False:raise AssertionError('Unexpected pre-score seal statement.')
        checks+=11
        row={'seed':seed,'arms':{},'initial_gradient_passed':result['initial_gates']['initial_gradient']['passed'],
             'initial_mesh_passed':result['initial_gates']['initial_mesh']['passed'],
             'final_population_mesh':result['final_population_mesh'],
             'full_clock':json.loads((directory/'FULL_CLOCK.json').read_text()),
             'results_sha256':digest(directory/'RESULTS.json')}
        for arm in protocol['arm_order'][str(seed)]:
            fit=json.loads((directory/(arm+'_FIT.json')).read_text())
            if fit!=result['fit'][arm]:raise AssertionError('Fit summary differs from result copy.')
            if digest(directory/(arm+'_FIT.json'))!=seal['fit_records'][arm]:raise AssertionError('Fit record differs from seal.')
            if digest(directory/'checkpoints'/(arm+'.npz'))!=seal['checkpoints'][arm]:raise AssertionError('Candidate differs from seal.')
            if fit['last_committed_update_cpu']>protocol['fit']['cpu_seconds_per_arm']:
                raise AssertionError('An over-budget candidate was committed.')
            if fit['actual_fit_cpu']<fit['last_committed_update_cpu'] or fit['updates']<1:
                raise AssertionError('Fit accounting is inconsistent.')
            if fit['examples_seen']!=fit['updates']*protocol['fit']['batch_size']:
                raise AssertionError('Example accounting is inconsistent.')
            if len(fit['discarded_trial_costs'])!=fit['over_budget_trials_discarded']:
                raise AssertionError('Discarded trial accounting differs.')
            if any(trial['committed'] for trial in fit['discarded_trial_costs']):
                raise AssertionError('Over-budget trial declared committed.')
            checks+=8;metrics={};cal_logits=[];cal_y=[]
            for key in protocol['evaluation']['panels']:
                path=directory/'predictions'/(arm+'_'+key+'.npz')
                if digest(path)!=result['prediction_sha256'][path.name]:raise AssertionError('Prediction identity differs.')
                with np.load(path,allow_pickle=False) as data:
                    logits=data['logits'].copy()
                    for role in ['y','speaker','record']:
                        if not np.array_equal(data[role],panels[key][role]):raise AssertionError('Prediction panel indexes differ.')
                labels=panels[key]['y']
                if logits.shape!=(len(labels),10) or not np.isfinite(logits).all():raise AssertionError('Logit shape/domain invalid.')
                accuracy=float(np.mean(logits.argmax(axis=1)==labels));loss=entropy(logits,labels)
                declared=result['metrics'][arm][key]
                error=max(abs(accuracy-declared['accuracy']),abs(loss-declared['cross_entropy']))
                if error>2e-12:raise AssertionError('Independent metric recount differs.')
                max_error=max(max_error,error);checks+=7
                metrics[key]={'accuracy':accuracy,'cross_entropy':loss,'examples':len(labels),
                              'speakers':len(np.unique(panels[key]['speaker']))}
                if key in protocol['data']['fit']:cal_logits.append(logits);cal_y.append(labels)
            first=np.asarray(fit['first_minibatch_indices'],dtype=int)
            loss=entropy(np.concatenate(cal_logits)[first],np.concatenate(cal_y)[first])
            error=abs(loss-result['metrics'][arm]['fixed_first_minibatch_final_loss'])
            if error>2e-12:raise AssertionError('First-minibatch loss recount differs.')
            max_error=max(max_error,error);checks+=1
            row['arms'][arm]={'metrics':metrics,'updates':fit['updates'],'examples_seen':fit['examples_seen'],
                'actual_fit_cpu':fit['actual_fit_cpu'],'actual_fit_wall':fit['actual_fit_wall'],
                'last_commit_cpu':fit['last_committed_update_cpu'],
                'changed_entries':sum(fit['changed_entries_by_group'].values()),
                'changed_entries_by_group':fit['changed_entries_by_group'],
                'first_minibatch_initial_loss':fit['first_minibatch_loss'],'first_minibatch_final_loss':loss,
                'scoring_cpu':result['metrics'][arm]['scoring_cpu'],
                'scoring_wall':result['metrics'][arm]['scoring_wall'],
                'retained_tape_bytes':fit['first_batch_retained_array_bytes']}
        runs.append(row)
    complete=sorted(seen)==sorted(protocol['seeds'])
    if not complete and not a.allow_incomplete:raise AssertionError('All three prescribed seeds are required for the final recount.')
    aggregate={}
    for arm in protocol['arm_order'][str(protocol['seeds'][0])]:
        aggregate[arm]={key:{'accuracy_mean':float(np.mean([r['arms'][arm]['metrics'][key]['accuracy'] for r in runs])),
                             'cross_entropy_mean':float(np.mean([r['arms'][arm]['metrics'][key]['cross_entropy'] for r in runs]))}
                        for key in protocol['evaluation']['panels']}
        aggregate[arm]['updates']=[r['arms'][arm]['updates'] for r in runs]
        aggregate[arm]['mean_actual_fit_cpu']=float(np.mean([r['arms'][arm]['actual_fit_cpu'] for r in runs]))
    record={'scope':'Independent arithmetic recount of already sealed cal/dev predictions; no fitting, model selection, or test access.',
            'complete_prespecified_seed_set':complete,'seeds':sorted(seen),'checks':checks,'maximum_metric_error':max_error,
            'source_protocol_sha256':expected_protocol,'recount_script_sha256':digest(Path(__file__)),
            'runs':sorted(runs,key=lambda r:protocol['seeds'].index(r['seed'])),'aggregate':aggregate,
            'inference_limit':'Development-only, three fixed seeds and untuned small reference baselines. No hypothesis-test or scaling claim.'}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'complete':complete,'seeds':sorted(seen),'checks':checks,
                      'maximum_metric_error':max_error,'aggregate':aggregate},indent=2))


if __name__=='__main__':main()
