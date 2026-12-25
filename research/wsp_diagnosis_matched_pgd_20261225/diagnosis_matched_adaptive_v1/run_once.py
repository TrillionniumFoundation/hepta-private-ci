"""One bounded adaptive run. Never resume or replace a failed execution."""
import os
import sys
import json
import hashlib
import signal
import resource
import time
from pathlib import Path
from datetime import datetime,timezone

START_CPU=time.process_time();START_WALL=time.perf_counter()
PROGRAM=Path(__file__).resolve().parent;PARENT=PROGRAM.parent
assert len(sys.argv)==5,'input-root retained-PGD-result-root new-result-root freeze-SHA256'
INPUTS,REFERENCE,RESULTS=(Path(x).resolve() for x in sys.argv[1:4])
RESULTS.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
utc=lambda:datetime.now(timezone.utc).isoformat()

def initial_dump(path,value):
    data=(json.dumps(value,indent=2)+'\n').encode();tmp=path.with_name(path.name+'.partial')
    with tmp.open('wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return sha(data)

dump=initial_dump
activity={'started_at_utc':utc(),'phase':'preflight','completed_real_updates':0,
          'completed_domains':0,'completed_cases':0,'checks_attempted':0,'checks_completed':0,
          'synthetic_optimizer_updates':0,'new_direct_solves':0,'new_model_calls':0,
          'preseal_reference_reads':0,'inflight':None,'completed':False}
def persist():dump(RESULTS/'PROGRESS.json',activity)
def deadline(signum,frame):raise TimeoutError('FROZEN_CPU_OR_WALL_DEADLINE')
signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline)
signal.alarm(90)
try:
    persist()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU,(59,60))
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    freeze_path=PROGRAM/'EXECUTION_FREEZE.json'
    assert sha(freeze_path.read_bytes())==sys.argv[4]
    freeze=json.loads(freeze_path.read_text())
    for root,key in [(PROGRAM,'program_files'),(PARENT,'dependency_files'),(INPUTS,'input_files')]:
        for entry in freeze[key]:
            f=root/entry['path'];assert f.stat().st_size==entry['bytes']
            assert sha(f.read_bytes())==entry['sha256']
    protocol=json.loads((PROGRAM/'PROTOCOL.json').read_text())
    assert protocol['check_steps']==[1<<i for i in range(11)]
    assert protocol['maximum_real_updates']==6144 and protocol['maximum_real_exact_checks']==66
    for key in protocol['thread_variables']:assert os.environ.get(key)=='1'
    OLD=PARENT/'diagnosis_matched_numpy_v1';QUANT=PARENT/'diagnosis_matched_quantized_stop_v1'
    sys.path[:0]=[str(PROGRAM),str(OLD),str(QUANT)]
    import numpy as np
    import matched_core as core
    from io_utils import dump,save_array
    from science import validate_inputs
    from qualification import run as qualify
    from adaptive_driver import fit_case
    from postseal_cache import compare
    expected=json.loads((PROGRAM/'ENVIRONMENT_PREFREEZE.json').read_text())
    assert sys.version==expected['python'] and np.__version__==expected['numpy']
    assert sys.executable==expected['executable'] and 'torch' not in sys.modules
    def forbidden(*args,**kwargs):raise AssertionError('NO_NEW_DIRECT_OR_ADAM_SOLVE_AUTHORIZED')
    core.direct_solve=forbidden;core.numpy_adam_reference=forbidden
    environment={'at_utc':utc(),'python':sys.version,'numpy':np.__version__,'executable':sys.executable,
                 'affinity':sorted(os.sched_getaffinity(0)),
                 'threads':{k:os.environ[k] for k in protocol['thread_variables']},
                 'limits':protocol['limits'],'source_freeze_SHA256':sha(freeze_path.read_bytes()),
                 'protocol_SHA256':sha((PROGRAM/'PROTOCOL.json').read_bytes()),
                 'formal_cloud_used':False,'Torch_imported':False}
    dump(RESULTS/'ENVIRONMENT_BINDING.json',environment)
    activity['phase']='analytic_qualification';persist()
    qualification=qualify(PARENT/'diagnosis_matched_stop_v1/audit.py')
    dump(RESULTS/'QUALIFICATION.json',qualification)
    assert qualification['passed'] and qualification['synthetic_optimizer_updates']==0
    activity['phase']='all_input_bridges';persist()
    prepared,bridge=validate_inputs(OLD,INPUTS,protocol,RESULTS)
    assert all(x[4]['radius']>0 for x in prepared)
    dump(RESULTS/'INPUT_BRIDGES.json',bridge)
    fits=[]
    for item in prepared:
        fits.append(fit_case(item,RESULTS,activity,persist))
        activity['completed_cases']+=1;persist()
        print(json.dumps({'completed_case':fits[-1]['case'],'actual_updates':activity['completed_real_updates'],
                          'checks_completed':activity['checks_completed']}),flush=True)
    assert activity['completed_domains']==6 and activity['completed_real_updates']<=6144
    assert activity['checks_completed']==activity['checks_attempted']<=66
    seal={'sealed_at_utc':utc(),'all_six_final_candidates_sealed':True,
          'actual_updates':activity['completed_real_updates'],
          'preseal_reference_reads':0,'prior_label_exposure_disclosed':True,
          'candidates':{fit['case']:{name:{'metadata_SHA256':sha((RESULTS/fit['case']/(name+'.json')).read_bytes()),
                                        'artifact_SHA256':v['artifact_SHA256'],
                                        'full_state_SHA256':v['full_state_artifact_SHA256'],
                                        'tensor_identity':v['candidate_tensor_identity']}
                      for name,v in fit['candidates'].items()} for fit in fits}}
    seal_sha=dump(RESULTS/'CANDIDATE_SEAL.json',seal)
    activity['phase']='postseal_byte_identity_and_aggregate_reuse';persist()
    cache=compare(protocol,REFERENCE,RESULTS,fits,seal_sha)
    assert 'torch' not in sys.modules
    summary={'completed':True,'final_candidates':6,'actual_real_updates':activity['completed_real_updates'],
             'actual_exact_checks':activity['checks_completed'],
             'proved_domains':sum(v['fit']['stop_proved'] for f in fits for v in f['candidates'].values()),
             'steps_by_domain':{f['case']:{k:v['fit']['actual_updates'] for k,v in f['candidates'].items()} for f in fits},
             'qualification':qualification,'input_bridges':bridge,'candidate_seal_SHA256':seal_sha,
             'postseal_cache_SHA256':sha((RESULTS/'POSTSEAL_IDENTITY_AND_CACHED_QUALITY.json').read_bytes()),
             'postseal_cache_CPU_seconds':cache['CPU_seconds'],'postseal_cache_wall_seconds':cache['wall_seconds'],
             'new_direct_solves':0,'new_model_calls':0,'new_test_array_reads':0,
             'synthetic_optimizer_updates':0,'old_fixed_1024_trajectories_reconstructed':False}
    dump(RESULTS/'RESULT.json',summary);activity.update(completed=True,phase='complete',inflight=None)
except BaseException as error:
    import traceback
    activity.update(completed=False,phase='failed',error_type=type(error).__name__,error=str(error))
    dump(RESULTS/'FAILURE.json',{'at_utc':utc(),'activity':activity,'traceback':traceback.format_exc(),'automatic_retry':False})
    raise
finally:
    signal.alarm(0)
    activity.update(ended_at_utc=utc(),CPU_seconds=time.process_time()-START_CPU,
                    wall_seconds=time.perf_counter()-START_WALL,
                    maximum_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    persist();dump(RESULTS/'RUN_RECEIPT.json',activity)
