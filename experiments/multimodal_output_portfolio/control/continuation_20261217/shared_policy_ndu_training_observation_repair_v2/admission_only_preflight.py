"""ROOT one-shot input admission after v1's observed domain error. No training."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

START = time.monotonic()
SOURCE_SHA = "9a806729d083dd515509f4477aedb7e7110fb2471f07b82e439a8be3ba0c7f95"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def main():
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(15)
    for kind, soft, hard in ((resource.RLIMIT_CPU,10,11), (resource.RLIMIT_AS,256<<20,256<<20),
                            (resource.RLIMIT_FSIZE,1<<20,1<<20), (resource.RLIMIT_NOFILE,32,32),
                            (resource.RLIMIT_CORE,0,0)):
        a,b=resource.getrlimit(kind)
        h=hard if b==resource.RLIM_INFINITY else min(b,hard)
        s=min(soft,h) if a==resource.RLIM_INFINITY else min(a,soft,h)
        resource.setrlimit(kind,(s,h))
    root=Path(__file__).resolve().parent
    source_path=root/'shared_policy_ndu_training.py'
    source=source_path.read_bytes()
    bundle_path=root.parent/'shared_policy_ndu_training_v1/original_inputs_v2.zip'
    bundle=bundle_path.read_bytes()
    need(len(source)==56473 and hashlib.sha256(source).hexdigest()==SOURCE_SHA,'fixed_source')
    need(len(bundle)==670503 and hashlib.sha256(bundle).hexdigest()==BUNDLE_SHA,'fixed_bundle')
    module=types.ModuleType('hepta_shared_policy_v2_admission_only')
    module.__file__=str(source_path)
    sys.modules[module.__name__]=module
    exec(compile(source,str(source_path),'exec'),module.__dict__)
    members,contract,theta=module.unpack_originals(bundle)
    problems,admitted=module.admit_problem(members)
    need(len(problems)==8 and len(theta)==115,'full_original_scope')
    need(all(v==0 for k,v in module.COUNTERS.items() if k!='checks'),'no_scientific_calls')
    need(source_path.read_bytes()==source and bundle_path.read_bytes()==bundle,'unchanged_originals')
    result={'schema':'hepta.shared-policy-v2.admission-only.v1','complete':True,
            'logical_task':module.TASK,'later_colab_run_id':module.RUN_ID,
            'source_sha256':SOURCE_SHA,'bundle_sha256':BUNDLE_SHA,
            'admitted_problem':admitted,'counters':dict(module.COUNTERS),
            'called_functions':['unpack_originals','admit_problem'],
            'module_definition_loaded':True,'normal_cloud_environment_gate_exercised':False,
            'normal_attestation_or_Colab_execution_claimed':False,
            'new_gradient_model_optimizer_calls':0,'actual_python':sys.version,
            'source_and_bundle_unchanged':True,'cpu_seconds':time.process_time(),
            'wall_seconds':time.monotonic()-START}
    body=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    need(len(body)<=65536,'result_cap')
    output=root/'ADMISSION_ONLY_ACTUAL.json'
    with output.open('xb') as f:
        need(f.write(body)==len(body),'whole_write')
    need(output.read_bytes()==body,'whole_readback')
    signal.alarm(0)
    print(json.dumps({'complete':True,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),
                      'counters':module.COUNTERS,'cpu_seconds':time.process_time()}))

if __name__=='__main__':
    main()
