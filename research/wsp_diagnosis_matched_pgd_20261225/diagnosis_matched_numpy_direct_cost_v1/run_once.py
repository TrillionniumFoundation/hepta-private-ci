"""Single same-environment cost revision, after the PGD quality result."""
import os
import sys
import json
import time
import resource
import signal
from pathlib import Path

START_CPU = time.process_time()
START_WALL = time.perf_counter()
OWN = Path(__file__).resolve().parent
assert len(sys.argv) == 5
PROGRAM, INPUTS, PGD_RESULTS, RESULTS = map(lambda x: Path(x).resolve(), sys.argv[1:])
RESULTS.mkdir(exist_ok=False)
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    assert os.environ.get(key) == '1'
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.nice(10)
resource.setrlimit(resource.RLIMIT_CPU,(500,550))
resource.setrlimit(resource.RLIMIT_AS,(1536*1024*1024,1536*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024*1024,32*1024*1024))


def timeout(signum,frame):
    raise TimeoutError('DIRECT_COST_540_SECOND_LIMIT')


signal.signal(signal.SIGALRM,timeout)
signal.alarm(540)
sys.path.insert(0,str(PROGRAM))
import numpy as np
from io_utils import dump,sha,utc
from science import validate_inputs
from cost_cases import run

activity={'started_at_utc':utc(),'phase':'preflight','direct_solves_completed':0,
          'direct_solves_started':0,'optimizer_updates':0,'new_model_calls':0,
          'test_arrays_read':0,'completed':False}


def persist():
    dump(RESULTS/'PROGRESS.json',activity)


try:
    persist()
    contract=json.loads((OWN/'PROTOCOL.json').read_text())
    source_freeze=json.loads((OWN/'EXECUTION_FREEZE.json').read_text())
    for entry in source_freeze['files']:
        p=OWN/entry['path']
        assert p.stat().st_size==entry['bytes'] and sha(p.read_bytes())==entry['sha256']
    assert sha((PROGRAM/'EXECUTION_FREEZE.json').read_bytes())==contract['NumPy_PGD_source_freeze_SHA256']
    old_freeze=json.loads((PROGRAM/'EXECUTION_FREEZE.json').read_text())
    for base,key in [(PROGRAM,'program_files'),(INPUTS,'input_files')]:
        for entry in old_freeze[key]:
            p=base/entry['path']
            assert p.stat().st_size==entry['bytes'] and sha(p.read_bytes())==entry['sha256']
    env=json.loads((PROGRAM/'ENVIRONMENT_PREFREEZE.json').read_text())
    assert sys.version==env['python'] and np.__version__==env['numpy']
    assert sys.executable==env['executable'] and 'torch' not in sys.modules
    for name,digest in contract['prior_PGD_result_SHA256'].items():
        assert sha((PGD_RESULTS/name).read_bytes())==digest
    binding={'at_utc':utc(),'python':sys.version,'numpy':np.__version__,
             'executable':sys.executable,'affinity':sorted(os.sched_getaffinity(0)),
             'thread_environment':{k:os.environ[k] for k in contract['thread_variables']},
             'same_primary_environment_as_PGD':True,'Torch_imported':False,
             'source_freeze_SHA256':sha((OWN/'EXECUTION_FREEZE.json').read_bytes())}
    dump(RESULTS/'ENVIRONMENT_BINDING.json',binding)
    protocol=json.loads((PROGRAM/'PROTOCOL.json').read_text())
    prepared,bridge=validate_inputs(PROGRAM,INPUTS,protocol,RESULTS)
    dump(RESULTS/'INPUT_BRIDGES.json',bridge)
    result=run(prepared,INPUTS,PGD_RESULTS,RESULTS,contract,activity,persist)
    result['input_bridge']=bridge
    dump(RESULTS/'RESULT.json',result)
    activity.update(completed=True,phase='complete')
except BaseException as error:
    import traceback
    activity.update(completed=False,phase='failed',error_type=type(error).__name__,error=str(error))
    dump(RESULTS/'FAILURE.json',{'activity':activity,'traceback':traceback.format_exc(),'automatic_retry':False})
    raise
finally:
    signal.alarm(0)
    activity['ended_at_utc']=utc()
    activity['CPU_seconds']=time.process_time()-START_CPU
    activity['wall_seconds']=time.perf_counter()-START_WALL
    activity['maximum_RSS_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    persist()
    dump(RESULTS/'RUN_RECEIPT.json',activity)
    print(json.dumps(activity),flush=True)
