"""One frozen development/confirmation protocol. No production model writes."""
import os
for thread_key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                   'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[thread_key]='1'
import datetime
import json
from pathlib import Path
import signal
import sys
import time
import traceback
import numpy as np
import scipy
from threadpoolctl import threadpool_info
from fresh_interfaces_4304 import load_interfaces
from experiment_base import inputs, save, identity, sample, empty_cost
from development import develop
from confirmation import seal, evaluate
from aggregate import aggregate
from archive_evidence import archive

ROOT = Path(__file__).resolve().parent


def on_limit(signum,frame):
    raise RuntimeError('runtime resource signal '+str(signum)+'; preserve partial evidence without resampling')


def execute(out):
    cpu,wall = time.process_time(),time.perf_counter()
    protocol = json.loads((ROOT/'FROZEN_PROTOCOL.json').read_bytes())
    for name,pin in protocol['source_files'].items():
        assert identity((ROOT/name).read_bytes())==pin, 'frozen source identity '+name
    save(out/'FROZEN_PROTOCOL.json',protocol)
    runtime = {'python':sys.version,'numpy':np.__version__,'scipy':scipy.__version__,
        'threadpools':threadpool_info(),'cpu_affinity':sorted(os.sched_getaffinity(0)),
        'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'host':'formal HeptaRuntime execution when invoked by cloud_task.py; else explicit environment',
        'thread_environment':{k:os.environ[k] for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
              'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')}}
    assert all(pool['num_threads']==1 for pool in runtime['threadpools'])
    save(out/'RUNTIME_BEFORE_ENTROPY.json',runtime)
    model,bodies,known = inputs(ROOT/'private_inputs')
    for name,body in bodies.items():
        save(out/'candidates'/f'{name}.f64le',body.tobytes())
    assert identity((ROOT/'private_inputs/source_closure/SOURCE_IDENTITY.json').read_bytes())==protocol['source_closure_manifest']
    I = load_interfaces(np,ROOT/'private_inputs/source_closure')
    cost = empty_cost()
    bodies,known,fit = develop(I,model,bodies,known,out,cost)
    worlds,_ = sample(I,'confirmation',4,known,out/'confirmation')
    parent = seal(I,model,bodies,worlds,out,cost)
    results = evaluate(I,parent,worlds,out,cost)
    quality = aggregate(results,out)
    cost['whole_scientific_pipeline_before_packaging'] = {'cpu_seconds':time.process_time()-cpu,
        'wall_seconds':time.perf_counter()-wall,'includes_loader_development_training_confirmation_and_summary':True}
    save(out/'cost.json',cost)
    return {'status':'completed','quality':quality,'fit':fit,'cost':cost,'runtime':runtime,
            'protocol':identity((ROOT/'FROZEN_PROTOCOL.json').read_bytes()),'production_changes':0}


def main():
    destination = Path.cwd()
    out = destination/'scientific_evidence'
    assert not out.exists(), 'one execution only: do not overwrite old entropy or evidence'
    out.mkdir()
    signal.signal(signal.SIGXCPU,on_limit)
    signal.signal(signal.SIGTERM,on_limit)
    status = 0
    try:
        result = execute(out)
    except BaseException as error:
        status = 1
        result = {'status':'failed_retained','error_type':type(error).__name__,'error':str(error),
            'traceback':traceback.format_exc(),'resampling_performed':False,'production_changes':0}
        save(out/'FAILURE.json',result)
        print('scientific protocol failed; evidence retained:',str(error),flush=True)
    save(out/'summary.json',result)
    save(destination/'summary.json',result)
    archive(out,destination)
    print('protocol status',result['status'],flush=True)
    return status


if __name__=='__main__':
    raise SystemExit(main())
