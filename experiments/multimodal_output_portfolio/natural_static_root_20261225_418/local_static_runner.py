"""Independent local static-profile runner; never edits or imports the old role table."""
import argparse
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import subprocess
import sys
import time
from static_artifacts import digest,verify_sources

SCHEMA='hepta.natural.static.local.invocation.v1'
PROFILE='local-natural-static-cpu600-as16g-v1'
ROLES={'contract':'verify_contract.py','train':'run_static_phase.py','eval':'run_static_phase.py'}
LIMITS={'CPU':(550,560),'AS':(16<<30,16<<30),'FSIZE':(4<<20,4<<20),
        'NOFILE':(64,64),'CORE':(0,0)}


def create_json(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with open(path,'xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)


def configuration(path):
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out: raise ValueError('Duplicate invocation field')
            out[key]=value
        return out
    raw=Path(path).read_bytes()
    cfg=json.loads(raw,object_pairs_hook=unique)
    expected={'schema','profile','request_id','role','source_root','source_manifest_sha256',
              'python','job_root','argv'}
    if set(cfg)!=expected or cfg['schema']!=SCHEMA or cfg['profile']!=PROFILE or cfg['role'] not in ROLES:
        raise ValueError('Independent local static invocation and fixed role required')
    source=Path(cfg['source_root']);job=Path(cfg['job_root'])
    if (not source.is_absolute() or source.is_symlink() or source!=Path(__file__).resolve().parent
            or not job.is_absolute() or job.is_symlink() or job.is_relative_to(source)):
        raise ValueError('Own frozen source root and a new separate job directory')
    argv=cfg['argv']
    if type(argv) is not list or any(type(v) is not str for v in argv) or len(argv)%2:
        raise ValueError('Explicit paired CLI arguments')
    arguments=dict(zip(argv[::2],argv[1::2]))
    if len(arguments)*2!=len(argv) or arguments.get('--profile-source-sha256')!=cfg['source_manifest_sha256']:
        raise ValueError('Unique CLI arguments bound to frozen profile')
    output=Path(arguments.get('--output',''))
    if output.parent!=job:
        raise ValueError('New result must be inside this execution job')
    if cfg['role']=='contract':
        if set(arguments)!={'--profile-source-sha256','--output'}:
            raise ValueError('Public contract check has no private inputs')
    elif arguments.get('--phase')!=cfg['role']:
        raise ValueError('Local role must match scientific phase')
    return cfg,raw


def child(cfg,raw):
    for key,value in LIMITS.items():
        resource.setrlimit(getattr(resource,'RLIMIT_'+key),value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    observed={'rlimits':{k:list(resource.getrlimit(getattr(resource,'RLIMIT_'+k))) for k in LIMITS},
              'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
              'pid':os.getpid(),'python':sys.version.split()[0]}
    if (observed['rlimits']!={k:list(v) for k,v in LIMITS.items()}
            or len(observed['affinity'])!=1 or observed['nice']<15):
        raise ValueError('Actual child limits differ from frozen local profile')
    create_json(Path(cfg['job_root'])/'LOCAL_CHILD_RESOURCES.json',{
        'profile':PROFILE,'observed':observed,'invocation':digest(raw),
        'colab_identity_claimed':False,'old_runner_role_table_used':False})
    entry=Path(cfg['source_root'])/ROLES[cfg['role']]
    sys.argv=[str(entry),*cfg['argv']]
    runpy.run_path(str(entry),run_name='__main__')


def parent(cfg,raw,config_path):
    sources=verify_sources(cfg['source_root'],cfg['source_manifest_sha256'])
    root=Path(cfg['job_root'])
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    create_json(root/'LOCAL_INVOCATION.json',{'configuration':cfg,'identity':digest(raw)})
    create_json(root/'SOURCE_BEFORE.json',{'files':sources,'private_bank_files_read':0})
    env=os.environ.copy()
    for key in ('PYTHONPATH','PYTHONHOME'):
        env.pop(key,None)
    env.update(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
               MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
    started=time.perf_counter();timed_out=False
    with open(root/'stdout.txt','xb') as stdout,open(root/'stderr.txt','xb') as stderr:
        p=subprocess.Popen([cfg['python'],'-B','-E','-s',str(Path(__file__).resolve()),
            '--child','--config',str(Path(config_path).resolve())],cwd=root,env=env,
            stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
        try:
            p.wait(timeout=600)
        except subprocess.TimeoutExpired:
            timed_out=True
            if p.poll() is None: os.killpg(p.pid,signal.SIGTERM)
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                if p.poll() is None: os.killpg(p.pid,signal.SIGKILL)
                p.wait()
    after_error=None
    try:
        if Path(config_path).read_bytes()!=raw:
            raise ValueError('Invocation changed during phase')
        if verify_sources(cfg['source_root'],cfg['source_manifest_sha256'])!=sources:
            raise ValueError('Sources changed during phase')
    except Exception as error:
        after_error={'type':type(error).__name__,'message':str(error)}
    result={'schema':'hepta.natural.static.local.execution.v1','profile':PROFILE,
        'request_id':cfg['request_id'],'role':cfg['role'],'exit_code':p.returncode,
        'wall_seconds':time.perf_counter()-started,'wall_timeout':timed_out,
        'source_after_error':after_error,'automatic_retry':False,'colab_identity_claimed':False,
        'success':p.returncode==0 and not timed_out and after_error is None,
        'stdout':digest((root/'stdout.txt').read_bytes()),'stderr':digest((root/'stderr.txt').read_bytes())}
    create_json(root/'LOCAL_EXECUTION.json',result)
    print(json.dumps(result,sort_keys=True),flush=True)
    if not result['success']: raise SystemExit(1)


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('--config',required=True);p.add_argument('--child',action='store_true')
    args=p.parse_args();cfg,raw=configuration(args.config)
    child(cfg,raw) if args.child else parent(cfg,raw,args.config)
