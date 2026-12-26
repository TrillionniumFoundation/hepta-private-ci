"""One new PGD experiment, original science limits, durable failure records."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['PYTHONDONTWRITEBYTECODE']='1'
from execution_io import dump,sha
BASE=Path(__file__).resolve().parent

def main(output):
    output.mkdir(parents=True,exist_ok=False);start=time.perf_counter();cpu=time.process_time();status=1
    a={'schema':'heptatrader.wsp.matched.pgd.execution.v1','started_at_utc':datetime.now(timezone.utc).isoformat(),
       'science_complete':False,'phase':'preflight','failure':None,'completed_PGD_updates':0,'inflight':None,
       'captured_and_bridged_cases':0,'selected_cases':0,'test_replayed_cases':0,'test_access_started':False,'test_is_previously_exposed_repeat':True,
       'source_training_updates':0,'new_LLM_calls':0,'synthetic_Torch_updates':0,'actual_full_model_forward_calls':0,
       'common_feature_calls':0,'common_head_noop_calls':0,'eligible_update_ceiling':0}
    def persist():dump(output/'PROGRESS.json',a)
    try:
        assert sys.flags.optimize==0;os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU,(500,550));resource.setrlimit(resource.RLIMIT_AS,(8<<30,8<<30));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        def deadline(*_):raise TimeoutError('FROZEN_RESOURCE_LIMIT')
        signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline);signal.alarm(540)
        freeze=json.loads((BASE/'EXECUTION_FREEZE.json').read_text())
        for name,pin in freeze['source_SHA256'].items():assert sha((BASE/name).read_bytes())==pin,'SOURCE_CHANGED:'+name
        a['execution_freeze_SHA256']=sha((BASE/'EXECUTION_FREEZE.json').read_bytes())
        import numpy as np
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(42);torch.use_deterministic_algorithms(True)
        env={'at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'numpy':np.__version__,'torch':torch.__version__,
             'platform':platform.platform(),'affinity':sorted(os.sched_getaffinity(0)),'Torch_threads':torch.get_num_threads(),
             'Torch_interop_threads':torch.get_num_interop_threads(),'Torch_build':torch.__config__.show(),
             'versions_runtime_bound_not_predeclared':True,'real_model_calls':0,'real_updates':0,'execution_freeze_SHA256':a['execution_freeze_SHA256']}
        dump(output/'ENVIRONMENT_BEFORE_MODEL_WORK.json',env)
        a['phase']='synthetic_Torch_qualification';persist()
        from qualify_geometry import run as qualify
        def qualification_progress(receipt):
            dump(output/'TORCH_QUALIFICATION.json',receipt)
            a['synthetic_Torch_updates']=receipt['synthetic_Torch_updates'];persist()
        q=qualify(True,qualification_progress);assert q['qualified'] and q['synthetic_Torch_updates']==128
        a['synthetic_Torch_updates']=q['synthetic_Torch_updates'];persist()
        from pgd_experiment import run
        run(BASE,output,a,persist,start,np,torch)
        assert a['selected_cases']==a['test_replayed_cases']==3
        assert a['completed_PGD_updates']==a['eligible_update_ceiling']<=6144
        a['science_complete']=True;a['phase']='complete';status=0
    except BaseException as e:
        a['failure']={'type':type(e).__name__,'message':str(e)[:1600],'traceback':traceback.format_exc(limit=15)}
    finally:
        signal.alarm(0);a.update(finished_at_utc=datetime.now(timezone.utc).isoformat(),exit_code=status,
          CPU_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-start,max_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        persist();dump(output/'COMPLETION.json',a)
        print(json.dumps({k:a[k] for k in ['science_complete','phase','completed_PGD_updates','selected_cases','test_replayed_cases','failure','CPU_seconds','wall_seconds']}),flush=True)
    return status

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);raise SystemExit(main(p.parse_args().output))
