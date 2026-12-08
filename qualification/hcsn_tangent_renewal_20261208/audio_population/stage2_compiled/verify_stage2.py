"""No-real-data validation of the stage-two adapter and failure receipts.

Two updates on synthetic inputs/labels use the original fit function with an
explicit deterministic test clock. Those clock values are NOT measurements.
Actual validation CPU/wall and compiler subprocess CPU are reported separately.
"""
import time
START_WALL=time.perf_counter();START_CPU=time.process_time()
import resource
START_USAGE=resource.getrusage(resource.RUSAGE_CHILDREN)
START_CHILD=START_USAGE.ru_utime+START_USAGE.ru_stime
import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import run_compiled_population as runner
from backend_checks import validate_backend


class DeterministicTestClock:
    """Only the reference driver's local time binding is replaced temporarily."""
    def __init__(self):self.t=0.
    def process_time(self):self.t+=.1;return self.t
    def perf_counter(self):return time.perf_counter()


class RecordingModel:
    def __init__(self,model,expected):self.model=model;self.expected=expected;self.batches=[]
    def forward(self,theta,x,retain=True):
        index=len(self.batches)
        if index>=len(self.expected) or not np.array_equal(x,self.expected[index]):
            raise AssertionError('Synthetic minibatch prefix differs from the original generator.')
        self.batches.append(x.copy())
        return self.model.forward(theta,x,retain)
    def backward(self,*args):return self.model.backward(*args)


class FailBeforeForward:
    def forward(self,*args):raise ArithmeticError('Injected failure before any numerical forward or update.')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.work.exists() or a.output.exists():raise FileExistsError('Validation paths must be fresh.')
    a.work.mkdir(parents=True)
    protocol=json.loads((runner.HERE/'TRAINING_PROTOCOL.json').read_text())
    original=json.loads((runner.AUDIO/'TRAINING_PROTOCOL.json').read_text())
    manifest=json.loads((runner.AUDIO/'SOURCE_MANIFEST.json').read_text())
    for name,expected in manifest['source_sha256'].items():
        if runner.sha(runner.QUALIFICATION/name)!=expected:raise AssertionError('Original source changed.')
    compiled=runner.compile_library(a.work/'native/kernels.so')
    kernels=runner.Kernels(a.work/'native/kernels.so')
    batch,candidate_audio=runner.candidate_modules(kernels)
    backend=validate_backend(kernels,candidate_audio,runner.reference_audio,
        runner.reference_batch,runner.reference_core,protocol)
    if not backend['passed']:raise AssertionError('The prospective backend gate failed.')
    rng=np.random.default_rng(2026120805);x=rng.normal(size=(37,6,16));y=rng.integers(0,10,size=37)
    seed=271;stream=runner.reference_driver.batch_stream(37,32,seed)
    indices=[next(stream),next(stream)];expected=[x[i] for i in indices]
    ref=runner.reference_audio.PopulationAudio(seed=seed);candidate=candidate_audio.PopulationAudio(seed=seed)
    initial=ref.copy_initial_theta();candidate_initial=candidate.copy_initial_theta()
    initial_equal=all(np.array_equal(initial[k],candidate_initial[k]) for k in initial)
    config=dict(original['fit']);config['cpu_seconds_per_arm']=1.05
    outputs={};real_clock=runner.reference_driver.time;update_start=runner.phase_start()
    try:
        for name,model in (('reference',ref),('candidate',candidate)):
            runner.reference_driver.time=DeterministicTestClock()
            recorded=RecordingModel(model,expected)
            theta,summary=runner.reference_driver.fit(recorded,initial,x,y,seed,config)
            if summary['updates']!=2 or len(recorded.batches)!=2:
                raise AssertionError('The deterministic validation clock did not admit exactly two updates.')
            outputs[name]=(theta,summary)
    finally:runner.reference_driver.time=real_clock
    actual_update_validation_cost=runner.phase_elapsed(update_start)
    errors={k:float(np.max(np.abs(outputs['reference'][0][k]-outputs['candidate'][0][k]))) for k in initial}
    prefix_equal=(outputs['reference'][1]['first_minibatch_indices']==indices[0].tolist()==
                  outputs['candidate'][1]['first_minibatch_indices'])
    two_update={'kind':'Synthetic-only fixed-update validation, not a formal fit or measured fit-budget trial.',
        'examples':37,'batch_size':32,'seed':seed,'synthetic_rng_seed':2026120805,
        'updates_each':2,'first_and_wrapped_second_batch_indices':[i.tolist() for i in indices],
        'initial_theta_equal':initial_equal,'prefix_equal':prefix_equal,
        'maximum_theta_error_by_group':errors,'clock':'Deterministic test-only process_time increments; optimizer and batching are the unchanged fit function. These artificial clock values are not reported as execution measurements.',
        'actual_validation_cost':actual_update_validation_cost,
        'passed':initial_equal and prefix_equal and max(errors.values())<=5e-10}
    if not two_update['passed']:raise AssertionError('Synthetic same-prefix optimizer equivalence failed.')
    # An ordinary invalid-seed call reaches the real top-level catcher before
    # protocol/input access, compilation, numerical forwarding, or fitting.
    invalid=a.work/'invalid_seed'
    runner.RUN_CONTEXT.update(phase='arguments',output_created=False,panel=None)
    code=runner.entrypoint(['--data',str(a.work/'NO_DATA_EXISTS'),'--output',str(invalid),
        '--build',str(a.work/'NO_BUILD'),'--seed','-1'])
    invalid_record=json.loads((invalid/'FAILURE.json').read_text())
    if code!=1 or invalid_record['phase']!='arguments' or invalid_record['scientific_complete']:
        raise AssertionError('Early failure was not retained.')
    # Exercise the original FitFailure and the new partial-state persistence,
    # with no successful model forward and no optimizer update.
    partial=a.work/'injected_fit_failure';partial.mkdir()
    runner.RUN_CONTEXT.update(seed=seed,phase='fit',arm='compiled_population',panel=None,
        output=partial,output_created=True,data=a.work/'NO_DATA_EXISTS',build=a.work/'NO_BUILD')
    try:runner.reference_driver.fit(FailBeforeForward(),initial,x,y,seed,original['fit'])
    except runner.reference_driver.FitFailure as exc:
        if exc.summary['updates']!=0:raise AssertionError('Injected pre-forward failure performed an update.')
        runner.persist_failure(exc)
    else:raise AssertionError('Injected failure was not caught as FitFailure.')
    failure=json.loads((partial/'FAILURE.json').read_text())
    partial_path=partial/'PARTIAL_compiled_population_last_admitted.npz'
    with np.load(partial_path,allow_pickle=False) as checkpoint:
        retained=all(np.array_equal(checkpoint[k],v) for k,v in initial.items())
    failure_checks={'invalid_seed_exit':code,'invalid_seed_phase':invalid_record['phase'],
        'invalid_seed_no_build_created':not (a.work/'NO_BUILD').exists(),
        'pre_forward_updates':failure['last_admitted_updates'],'partial_initial_theta_retained_exactly':retained,
        'partial_sha256_matches':runner.sha(partial_path)==failure['last_admitted_checkpoint_sha256'],
        'clock_files_retained':(invalid/'FULL_CLOCK.json').is_file() and (partial/'FULL_CLOCK.json').is_file(),
        'data_arrays_decoded':0,'successful_updates_in_failure_probes':0}
    failures_pass=(failure_checks['invalid_seed_no_build_created'] and failure_checks['pre_forward_updates']==0 and
        retained and failure_checks['partial_sha256_matches'] and failure_checks['clock_files_retained'])
    if not failures_pass:raise AssertionError('Failure persistence gate failed.')
    for name,expected in manifest['source_sha256'].items():
        if runner.sha(runner.QUALIFICATION/name)!=expected:raise AssertionError('Original source changed during validation.')
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    children=usage.ru_utime+usage.ru_stime-START_CHILD;parent=time.process_time()-START_CPU
    result={'scope':'No actual audio array or real label was decoded. One compiled library; synthetic backend checks and exactly two synthetic updates per backend; failure probes have zero successful forwards/updates.',
        'source_sha256':{name:runner.sha(runner.HERE/name) for name in
            ('run_compiled_population.py','backend_checks.py','verify_stage2.py','TRAINING_PROTOCOL.json')},
        'legacy_manifest_sha256':runner.sha(runner.AUDIO/'SOURCE_MANIFEST.json'),
        'compile':compiled,'backend_checks':backend,'two_update_path_equivalence':two_update,
        'failure_checks':failure_checks,'all_checks_passed':backend['passed'] and two_update['passed'] and failures_pass,
        'complete_validation_cost':{'parent_cpu':parent,'compiler_and_other_child_cpu':children,
            'total_cpu':parent+children,'wall':time.perf_counter()-START_WALL,
            'scope':'Imports after time import, fresh compile/load, all synthetic gates, four total synthetic optimizer updates, both failure probes and validation work through receipt preparation. Excludes source authoring/review, initial interpreter startup and final receipt serialization.'}}
    runner.save_json(a.output,result)
    print(json.dumps({'all_checks_passed':result['all_checks_passed'],'maximum_two_update_parameter_error':max(errors.values()),
        'complete_validation_cost':result['complete_validation_cost']},indent=2))


if __name__=='__main__':
    with threadpool_limits(limits=1):main()
