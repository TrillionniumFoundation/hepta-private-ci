"""Synthetic folding and fail-closed orchestration checks; no real audio fit."""
import time
START_CPU=time.process_time();START_WALL=time.perf_counter()
import argparse
from contextlib import redirect_stderr,redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_limits

import ridge_head as ridge
import run_head_ridge as driver

HERE=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fold_case(rng,kind):
    n=53;features=rng.normal(size=(n,12))*np.exp(np.linspace(-2,1,12))+np.linspace(-.8,.7,12)
    if kind=='rank_deficient_and_std_floor':
        features[:,0]=0.;features[:,1]=2.;features[:,2]=rng.normal(0,1e-12,n)
        features[:,3]=features[:,4];features[:,5]=2*features[:,6]
    labels=rng.integers(0,10,n);solution,summary=ridge.fit_ridge(features,labels)
    z=(features-solution['feature_mean'])/solution['feature_scale']
    # Independent augmented least-squares formulation, with an unpenalized final intercept.
    design=np.column_stack([z,np.ones(n)])
    penalty=np.zeros((12,13));penalty[:,:12]=np.sqrt(n*ridge.REGULARIZATION)*np.eye(12)
    augmented=np.vstack([design,penalty]);target=np.vstack([np.eye(10)[labels],np.zeros((12,10))])
    reference=np.linalg.lstsq(augmented,target,rcond=None)[0]
    expected=np.vstack([solution['standardized_weight'],solution['target_mean']])
    solve_error=float(np.max(np.abs(reference-expected)/(1+np.abs(reference))))
    independent=rng.normal(size=(19,12))
    if kind=='rank_deficient_and_std_floor':
        independent[:,0]=0.;independent[:,1]=2.;independent[:,2]*=1e-12
        independent[:,3]=independent[:,4];independent[:,5]=2*independent[:,6]
    folded=independent@solution['head_weight']+solution['head_bias']
    standard=(independent-solution['feature_mean'])/solution['feature_scale']@solution['standardized_weight']+solution['target_mean']
    fold_error=float(np.max(np.abs(folded-standard)/(1+np.abs(standard))))
    theta={key:rng.normal(size=shape).astype(np.float64) for key,shape in ridge.THETA_SHAPES.items()}
    before={key:ridge.array_digest(v) for key,v in theta.items()}
    candidate,identity=ridge.replace_head(theta,solution)
    assert before=={key:ridge.array_digest(v) for key,v in theta.items()}
    assert identity['hidden_unchanged'] and identity['hidden_slots_unchanged']==174 and identity['head_slots_written']==130
    direct=features@candidate['head_weight']+candidate['head_bias']
    objective=float(np.sum((direct-np.eye(10)[labels])**2)/n+ridge.REGULARIZATION*np.sum(solution['standardized_weight']**2))
    objective_error=abs(objective-summary['ridge_objective'])
    assert solve_error<1e-10 and fold_error<1e-10 and objective_error<1e-10
    if kind=='rank_deficient_and_std_floor':assert set(summary['floored_components'])=={0,1,2}
    return {'passed':True,'independent_augmented_intercept_solution_scaled_error':solve_error,
        'unseen_synthetic_rows_fold_scaled_error':fold_error,'direct_folded_objective_absolute_error':objective_error,
        'parameter_identity':identity,'ridge':summary}


def input_failures(rng):
    x=rng.normal(size=(24,12));y=np.arange(24)%10;result={}
    cases={'nonfinite':(x.copy(),y),'wrong_feature_shape':(x[:,:11],y),
        'invalid_label':(x,np.full(24,10)),'noninteger_label':(x,y.astype(float))}
    cases['nonfinite'][0][0,0]=np.nan
    for name,(features,labels) in cases.items():
        try:ridge.fit_ridge(features,labels)
        except ValueError:result[name]={'passed':True,'exception_type':'ValueError'}
        else:raise AssertionError('Invalid ridge input was accepted: '+name)
    failure=np.linalg.LinAlgError('synthetic factorization failure')
    with patch.object(ridge.np.linalg,'cholesky',side_effect=failure) as factor:
        try:ridge.fit_ridge(x,y)
        except np.linalg.LinAlgError as observed:assert observed is failure
        else:raise AssertionError('Unexpected factorization fallback.')
        assert factor.call_count==1
    result['factorization_no_fallback']={'passed':True,'factorizations_attempted':1}
    return result


def development_guards(work):
    data=work/'synthetic_data';output=work/'synthetic_seal';data.mkdir();output.mkdir();(output/'checkpoints').mkdir()
    path=data/'new_dev.npz';np.savez_compressed(path,x=np.zeros((2,6,16)),y=np.array([0,1]),
        speaker=np.array([1,2]),record=np.array([100,101]))
    cases={}
    def refusal(name):
        with patch.object(driver.reference,'load_panel',side_effect=AssertionError('Decode before valid seal.')) as decode:
            try:driver.load_panel('new_dev',data,output,sha(path))
            except (FileNotFoundError,ValueError):pass
            else:raise AssertionError('Premature development access was admitted.')
            assert decode.call_count==0
        cases[name]={'passed':True,'array_decode_calls':0}
    refusal('missing_seal')
    for candidate in driver.CANDIDATES:np.savez_compressed(output/'checkpoints'/(candidate+'.npz'),synthetic=np.zeros(1))
    checkpoints={candidate:sha(output/'checkpoints'/(candidate+'.npz')) for candidate in driver.CANDIDATES}
    seal={'checkpoints':{'initial_hidden':checkpoints['initial_hidden']},'development_panels_decoded':[],'sealed_file_sha256':{}}
    driver.save(output/'FIT_SEAL.json',seal);refusal('only_one_candidate_sealed')
    seal['checkpoints']=checkpoints;driver.save(output/'FIT_SEAL.json',seal)
    decoded=driver.load_panel('new_dev',data,output,sha(path));assert np.array_equal(decoded['y'],[0,1])
    cases['both_candidates_sealed']={'passed':True,'synthetic_examples_decoded':2}
    checkpoint=output/'checkpoints/stage2_hidden.npz';checkpoint.write_bytes(checkpoint.read_bytes()+b'tamper')
    refusal('changed_candidate_after_seal')
    return cases


def driver_failures(work):
    cases={}
    for name,seed in (('invalid_seed',123),('source_role_mismatch',271)):
        output=work/name;captured=io.StringIO()
        with patch.object(driver,'compile_helpers',side_effect=AssertionError('No compiler permitted.')) as compiler,\
             patch.object(driver.reference,'load_panel',side_effect=AssertionError('No real arrays permitted.')) as decode,\
             patch.object(driver,'verify_roles',side_effect=ValueError('Synthetic source role mismatch.')) as roles,\
             redirect_stdout(captured),redirect_stderr(captured):
            status=driver.entrypoint(['--seed',str(seed),'--data',str(work/'no_real_inputs'),
                '--output',str(output),'--build',str(work/(name+'_native'))])
        failure=json.loads((output/'FAILURE.json').read_text())
        assert status==1 and compiler.call_count==0 and decode.call_count==0
        assert failure['diagnostic_complete'] is False and failure['development_panels_decoded']==[]
        assert failure['retained_checkpoints']=={} and failure['complete_seal_present'] is False
        assert failure['phase']==('seed_admission' if name=='invalid_seed' else 'role_validation')
        assert roles.call_count==(0 if name=='invalid_seed' else 1)
        assert json.loads((output/'FULL_CLOCK.json').read_text())['status']=='failed'
        cases[name]={'passed':True,'compiler_calls':0,'real_array_decode_calls':0,
            'failure_phase':failure['phase'],'failure_receipt_sha256':sha(output/'FAILURE.json')}
        original_sha=sha(output/'FAILURE.json')
        with redirect_stdout(captured),redirect_stderr(captured):
            assert driver.entrypoint(['--seed','271','--data',str(work/'no_real_inputs'),
                '--output',str(output),'--build',str(work/'never')])==1
        assert sha(output/'FAILURE.json')==original_sha
        cases[name]['existing_output_not_overwritten']=True
    return cases


def compiler_failures(work,protocol):
    result={}
    for kind in ('nonzero','timeout'):
        build=work/('synthetic_compiler_'+kind)
        exception=subprocess.TimeoutExpired(['synthetic-cc'],60,output=b'partial out\n',stderr=b'partial err\n')
        def fake_run(command,**kwargs):
            if kind=='timeout':raise exception
            return subprocess.CompletedProcess(command,17,'partial out\n','partial err\n')
        with patch.object(driver.subprocess,'run',side_effect=fake_run) as child:
            try:driver.compile_helpers(build,protocol)
            except (RuntimeError,subprocess.TimeoutExpired):pass
            else:raise AssertionError('Synthetic compiler failure returned a library.')
        record=json.loads((build/'COMPILATION.json').read_text())
        assert child.call_count==1 and record['success'] is False and 'library_sha256' not in record
        assert (build/'compiler_stdout.txt').read_bytes()==b'partial out\n'
        assert (build/'compiler_stderr.txt').read_bytes()==b'partial err\n'
        result[kind]={'passed':True,'simulated_subprocess_calls':child.call_count,'actual_compile_calls':0,
            'receipt_sha256':sha(build/'COMPILATION.json')}
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.output.exists():raise FileExistsError('New synthetic receipt required.')
    a.work.mkdir(parents=True,exist_ok=False);protocol=json.loads((HERE/'PROTOCOL.json').read_text())
    rng=np.random.default_rng(protocol['synthetic_validation']['rng_seed'])
    with threadpool_limits(limits=1):
        result={'folding':{kind:fold_case(rng,kind) for kind in ('ordinary','rank_deficient_and_std_floor')},
            'input_failures':input_failures(rng),'development_guards':development_guards(a.work),
            'driver_failures':driver_failures(a.work),'compiler_failures':compiler_failures(a.work,protocol)}
    result.update(all_checks_passed=True,real_audio_arrays_decoded=0,real_audio_fits=0,
        native_model_calls=0,actual_compiler_invocations=0,
        source_sha256={name:sha(HERE/name) for name in
            ('PROTOCOL.json','SOURCE_MANIFEST.json','ridge_head.py','run_head_ridge.py','verify_head_ridge.py')},
        full_utility_clock={'parent_cpu':time.process_time()-START_CPU,'wall':time.perf_counter()-START_WALL,
            'scope':'Imports and all synthetic algebra/failure checks; no actual compiler subprocess, real feature construction or real fit. Final serialization and pre-clock startup excluded.'})
    driver.save(a.output,result)
    print(json.dumps({'all_checks_passed':True,'result_sha256':sha(a.output),'clock':result['full_utility_clock']}))


if __name__=='__main__':main()
