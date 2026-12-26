"""One bounded scalar study, with frozen input/source pins and durable phases."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import time
import prior_core
import qualification
import actual

ROOT=Path(__file__).resolve().parent


def save(path, value):
    raw=value if type(value)is bytes else (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<4*1024*1024
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('xb')as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)
    descriptor=os.open(str(path.parent),os.O_RDONLY)
    os.fsync(descriptor);os.close(descriptor)
    return {'file':path.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def stop(signum,frame):
    raise RuntimeError('BOUND_EXHAUSTED_'+str(signum))


def run():
    start=time.process_time();wall=time.perf_counter()
    folder=ROOT/'run';folder.mkdir(exist_ok=False)
    protocol_raw=(ROOT/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    result={'schema':'hepta-Q32-certified-root-mixture-study-v1','completed':False,
        'phase':'source_and_input_qualification','protocol_sha256':hashlib.sha256(protocol_raw).hexdigest(),
        'new_Actor_calls':0,'new_DP_calls':0,'new_worlds':0,'new_gradients':0,
        'new_random_draws':0,'new_episodes':0,'native_calls':0,'owner_calls':0,
        'original_E6_parameter_updates':0,'fresh_confirmation':False,
        'physical_compute_price':'unknown','known_laws_both_used_for_design':True,
        'existing_owner_callback_scope_reused':False,'new_control_parameter_words':0,
        'real_calculation_started':False,'synthetic_qualification_completed':False}
    def phase(name,bounds):
        result['phase']=name;result['active_bounds']=bounds
        result['current_prior_scalar_counts']=dict(prior_core.COUNTS)
        save(folder/'SUMMARY.json',result)
    resource.setrlimit(resource.RLIMIT_CPU,(20,24))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGALRM,stop);signal.alarm(30)
    try:
        phase('source_and_input_qualification',{})
        for name,pin in protocol['source_and_input_pins'].items():
            raw=(ROOT/name).read_bytes()
            assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],name
        phase('synthetic_qualification',{'fixtures':[0,4],'real_PMF_work':[0,0]})
        qualified=qualification.qualify()
        result['qualification']=save(folder/'QUALIFICATION.json',qualified)
        result['synthetic_qualification_completed']=True
        result['synthetic_prior_scalar_counts']=dict(prior_core.COUNTS)
        prior_core.COUNTS.clear()
        result['real_calculation_started']=True
        phase('actual_input_decode',{'saved_PMF_decode_calls':[0,6]})
        actual.execute(protocol,folder,result,save,phase)
        result.pop('active_bounds',None)
    except BaseException as error:
        result['completed']=False
        result['failure']={'kind':type(error).__name__,'message':str(error)[:240]}
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        if result['real_calculation_started']:
            result['real_prior_scalar_counts']=dict(prior_core.COUNTS)
        else:
            result['real_prior_scalar_counts']={}
            result['unfinished_synthetic_prior_scalar_counts']=dict(prior_core.COUNTS)
        result['CPU_seconds']=time.process_time()-start
        result['wall_seconds']=time.perf_counter()-wall
        result['max_RSS_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        try:
            save(folder/'RESULT.json',result)
        except BaseException as error:
            result['completed']=False;result['result_save_failure']=type(error).__name__
        try:
            save(folder/'SUMMARY.json',result)
        except BaseException:
            pass
    print(json.dumps({'completed':result['completed'],'phase':result['phase'],
        'failure':result.get('failure'),'CPU_seconds':result['CPU_seconds']}))
    return 0 if result['completed']else 1


if __name__=='__main__':
    raise SystemExit(run())
