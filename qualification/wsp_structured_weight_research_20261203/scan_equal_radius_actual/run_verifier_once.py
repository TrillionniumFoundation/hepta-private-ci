"""One bounded audit owner; preserves failure and never repeats inference."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def main():
    root = Path(__file__).resolve().parent
    plan = json.loads((root/'VERIFIER_PROTOCOL_FROZEN.json').read_text())
    assert hashlib.sha256((root/'verify_stored_artifacts.py').read_bytes()).hexdigest() == plan['verifier_sha256']
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == plan['owner_sha256']
    out = root/'independent_artifact_audit_v1'
    out.mkdir(exist_ok=False)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (11, 12))
    env = dict(os.environ)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[key] = '1'
    start = time.monotonic()
    with (out/'STDOUT.txt').open('xb') as stdout, (out/'STDERR.txt').open('xb') as stderr:
        proc = subprocess.Popen([sys.executable,str(root/'verify_stored_artifacts.py'),
            '--protocol',str(root/'VERIFIER_PROTOCOL_FROZEN.json'),'--out',str(out/'RESULT.json')],
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, env=env,
            start_new_session=True, preexec_fn=limits)
        killed = False
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            killed = True
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    wall = time.monotonic()-start
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = used.ru_utime+used.ru_stime
    own = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu = own.ru_utime+own.ru_stime
    complete = False
    if (out/'RESULT.json').exists():
        result = json.loads((out/'RESULT.json').read_text())
        complete = result['status'] == 'PASS'
    within = child_cpu <= 10 and wall <= 20 and child_cpu+owner_cpu <= 11
    receipt = {'schema':'hepta.public-scan.artifact-audit.owner.v1',
        'status':'COMPLETE_WITHIN_BUDGET' if complete and within and proc.returncode == 0 and not killed else 'FAILED_RETAINED',
        'attempts':1,'automatic_retry':False,'exit_code':proc.returncode,'watchdog_killed':killed,
        'waited_child_CPU_seconds':child_cpu,'full_owner_CPU_seconds_before_receipt':owner_cpu,
        'combined_CPU_seconds_before_receipt':child_cpu+owner_cpu,'child_wall_seconds':wall,
        'acceptance_child_CPU_limit':10,'acceptance_combined_CPU_limit':11,'acceptance_wall_limit':20,
        'new_neural_forwards':0,'new_gradient_calls':0,'new_optimizer_steps':0,
        'cost_boundary':'Complete waited child and full owner CPU before small final receipt serialization/exit; wall covers child start through wait including polling delay.',
        'result_sha256':hashlib.sha256((out/'RESULT.json').read_bytes()).hexdigest() if complete else None}
    (out/'EXTERNAL_COST.json').write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print(json.dumps(receipt),flush=True)
    return 0 if receipt['status']=='COMPLETE_WITHIN_BUDGET' else 2


if __name__ == '__main__':
    raise SystemExit(main())
