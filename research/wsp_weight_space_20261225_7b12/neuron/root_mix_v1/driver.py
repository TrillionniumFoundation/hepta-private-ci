"""Frozen exact root-mixture study on six previously exposed saved PMFs."""
import argparse
import json
from pathlib import Path
import resource
import signal
import time
import zipfile
import codec
import core
from qualification import qualify
from evaluate import actual
from io_helpers import persist

def main(args):
    start,wall=time.process_time(),time.perf_counter()
    args.output.mkdir(parents=True,exist_ok=False)
    pb=(Path(__file__).parent/'PROTOCOL.json').read_bytes();protocol=json.loads(pb)
    for name,pin in protocol['sources'].items():
        b=(Path(__file__).parent/name).read_bytes()
        assert len(b)==pin['bytes'] and codec.sha(b)==pin['sha256']
    result={'schema':'hepta-known-two-law-root-mixture-v1','completed':False,
        'protocol_sha256':codec.sha(pb),'new_Actor_calls':0,'new_DP_calls':0,
        'new_worlds':0,'new_gradients':0,'new_random_draws':0,'new_actual_episodes':0,
        'original_E6_parameter_updates':0,'physical_compute_price':'unknown',
        'independent_law_used_for_robust_design':True,'fresh_confirmation':False,
        'production_adoption':False,'saved_joint_PMFS_decoded':0}
    real=False
    def phase(name,bound):
        result['phase']=name;result['real_optimization_invocation_bound']=bound
        result['current_core_counts']=dict(core.COUNTS)
        if name=='selected_joint_distribution_validation':
            result['joint_distribution_constructions_bound']=[0,2]
        persist(args.output/'SUMMARY.json',result)
    try:
        phase('synthetic_qualification',[0,0]);core.COUNTS.clear()
        result['qualification']=persist(args.output/'QUALIFICATION.json',qualify())
        result['qualification_completed']=True
        core.COUNTS.clear();real=True;phase('six_pinned_PMFs',[0,0])
        b=args.input.read_bytes()
        assert len(b)==protocol['input']['bytes'] and codec.sha(b)==protocol['input']['sha256']
        data={}
        with zipfile.ZipFile(args.input) as z:
            assert set(z.namelist())==set(protocol['PMFS'])
            for name,pin in protocol['PMFS'].items():
                raw=z.read(name)
                assert len(raw)==pin['bytes'] and codec.sha(raw)==pin['sha256']
                data[name]=codec.pmf(raw);result['saved_joint_PMFS_decoded']+=1
        actual(data,protocol,args.output,result,phase)
    except Exception as exc:
        result['failure_type']=type(exc).__name__
    finally:
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(real_core_counts=dict(core.COUNTS) if real else {},
            unfinished_qualification_counts=dict(core.COUNTS) if not real else {},
            CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall,
            max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:persist(args.output/'RESULT.json',result)
        except Exception:result['completed']=False;result['result_write_failed']=True
        persist(args.output/'SUMMARY.json',result)
    print(json.dumps({k:result.get(k) for k in ('completed','failure_type','CPU_seconds','probability_display','nonzero_edit_from_safe','real_core_counts')},sort_keys=True))
    return result['completed']

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(20,24));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    signal.signal(signal.SIGXCPU,lambda *_:(_ for _ in ()).throw(TimeoutError('CPU bound')))
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('wall bound')));signal.alarm(30)
    raise SystemExit(0 if main(args) else 2)
