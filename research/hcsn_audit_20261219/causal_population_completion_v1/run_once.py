"""One controlled invocation of the published causal-population qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(source_commit, execution_freeze_sha256):
    root=Path(__file__).resolve().parent
    execution=root/'execution_original_v1'
    output=root/'results_original_v1'
    execution.mkdir(exist_ok=False)
    if output.exists():
        raise RuntimeError('Original output already exists; no producer invocation')
    manifest_path=root/'SOURCE_FREEZE.json'
    contract_path=root/'EXECUTION_FREEZE.json'
    if digest(contract_path)!=execution_freeze_sha256:
        raise RuntimeError('Execution contract hash mismatch')
    contract=json.loads(contract_path.read_text())
    if digest(root/'run_once.py')!=contract['controller_sha256']:
        raise RuntimeError('Controller hash mismatch')
    if digest(manifest_path)!=contract['producer_manifest_sha256']:
        raise RuntimeError('Producer manifest hash mismatch')
    manifest=json.loads(manifest_path.read_text())
    before={row['file']:digest(root/row['file']) for row in manifest['files']}
    expected={row['file']:row['sha256'] for row in manifest['files']}
    if before!=expected:
        (execution/'source_identity_failure.json').write_text(json.dumps({'actual':before,'expected':expected},indent=2)+'\n')
        raise RuntimeError('Frozen source mismatch; no producer invocation')
    env=os.environ.copy()
    threads={key:'1' for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                                'NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}
    env.update(threads)
    command=[sys.executable,'-B',str(root/'qualify_causal_population.py'),'--output',str(output),
             '--manifest-sha256',digest(manifest_path),'--source-commit',source_commit]
    def limits():
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    started=time.perf_counter()
    timeout=False
    launch_exception=None
    with (execution/'stdout.txt').open('xb') as stdout,(execution/'stderr.txt').open('xb') as stderr:
        try:
            child=subprocess.run(command,cwd=root,env=env,stdout=stdout,stderr=stderr,
                                 preexec_fn=limits,timeout=120,check=False)
            exit_code=child.returncode
        except subprocess.TimeoutExpired:
            timeout=True
            exit_code=None
        except Exception as error:
            launch_exception={'type':type(error).__name__,'reason':str(error)}
            exit_code=None
    elapsed=time.perf_counter()-started
    after={row['file']:digest(root/row['file']) for row in manifest['files']}
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={'schema':'hcsn.causal-population.controller.v1','source_commit':source_commit,
             'execution_freeze_sha256':execution_freeze_sha256,'producer_manifest_sha256':digest(manifest_path),
             'command':command,'python':platform.python_version(),'exit_code':exit_code,
             'timed_out':timeout,'launch_exception':launch_exception,
             'requested_thread_environment':threads,
             'thread_scope':'Environment requests; native BLAS thread getter and CPU affinity not verified.',
             'wall_seconds':elapsed,'child_user_seconds':usage.ru_utime,'child_system_seconds':usage.ru_stime,
             'child_maxrss_bytes_linux':usage.ru_maxrss*1024,
             'limits':{'address_space_bytes':1024**3,'cpu_seconds':60,'wall_timeout_seconds':120},
             'source_before':before,'source_after':after,'source_identities_unchanged':before==after,
             'controller_unchanged':digest(root/'run_once.py')==contract['controller_sha256'],
             'stdout_bytes':(execution/'stdout.txt').stat().st_size,
             'stderr_bytes':(execution/'stderr.txt').stat().st_size,
             'scientific_summary_exists':(output/'summary.json').exists()}
    (execution/'receipt.json').write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print(json.dumps(receipt,allow_nan=False))
    return 0 if exit_code==0 and not timeout and before==after and receipt['controller_unchanged'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit',required=True)
    parser.add_argument('--execution-freeze-sha256',required=True)
    args=parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',args.source_commit):
        parser.error('Full source commit required')
    if not re.fullmatch('[0-9a-f]{64}',args.execution_freeze_sha256):
        parser.error('Full execution freeze SHA256 required')
    raise SystemExit(main(args.source_commit,args.execution_freeze_sha256))
