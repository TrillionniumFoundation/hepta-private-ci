"""One bounded stdlib qualification; preserve every original outcome."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
import traceback

BASE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
SOURCE=BASE/'holding_exchange_candidate_v2'
OUTPUT=BASE/'execution/holding_exchange_actual_rog_v2'
FREEZE='1900c12bb6b4a0bac626fd3af6afafae91e7563814e1a08ca31d01873219f54b'


def identity(path):
    b=path.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def write(path,value):
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def main():
    OUTPUT.mkdir(parents=True,exist_ok=False)
    start=time.monotonic();process=None
    receipt=dict(passed=False,launch_count=0,timed_out=False,error=None,source_freeze_sha256=FREEZE)
    try:
        freeze_path=SOURCE/'SOURCE_FREEZE.json';assert identity(freeze_path)['sha256']==FREEZE
        freeze=json.loads(freeze_path.read_bytes())
        expected={n:{k:r[k] for k in ('bytes','sha256')} for n,r in freeze['files'].items()}
        before={n:identity(SOURCE/n) for n in expected};assert before==expected
        command=['/usr/bin/python3','-B',str(SOURCE/'qualify_holding.py'),'--output',str(OUTPUT/'results')]
        environment=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
        def limits():
            os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
            resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
            write(OUTPUT/'RESOURCE_LIMITS.json',dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
                rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),child_deadline_seconds=10))
        with (OUTPUT/'stdout.log').open('xb') as out,(OUTPUT/'stderr.log').open('xb') as err:
            process=subprocess.Popen(command,stdout=out,stderr=err,env=environment,
                start_new_session=True,preexec_fn=limits)
            receipt.update(launch_count=1,command=command,pid=process.pid)
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:receipt['timed_out']=True
            finally:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait(timeout=3)
        after={n:identity(SOURCE/n) for n in expected}
        assert identity(freeze_path)['sha256']==FREEZE
        report=json.loads((OUTPUT/'results/QUALIFICATION.json').read_bytes()) if (OUTPUT/'results/QUALIFICATION.json').exists() else None
        receipt.update(exit_code=process.returncode,sources_before=before,sources_after=after,
            sources_unchanged=before==after,stdout=identity(OUTPUT/'stdout.log'),stderr=identity(OUTPUT/'stderr.log'),
            qualification=identity(OUTPUT/'results/QUALIFICATION.json') if report is not None else None,
            scientific_result=report['passed'] if report is not None else None)
        receipt['artifacts']={str(p.relative_to(OUTPUT)):identity(p) for p in sorted((OUTPUT/'results').rglob('*')) if p.is_file()}
        actual_limits=json.loads((OUTPUT/'RESOURCE_LIMITS.json').read_bytes())
        assert len(actual_limits['cpu_affinity'])==1 and actual_limits['rlimit_as']==[134217728,134217728]
        receipt['actual_resources']=actual_limits
        receipt['passed']=(process.returncode==0 and not receipt['timed_out'] and before==after
            and report is not None and report['passed'] is True and report['case_count']==120
            and all(report[key]==0 for key in ('model_calls','native_calls','training_updates','nonlinear_inverse_solves')))
    except BaseException:
        receipt['error']=traceback.format_exc();receipt['passed']=False
    finally:
        receipt.update(wall_seconds=time.monotonic()-start,runner=identity(Path(__file__)),
            training_updates=0,native_invocations=0,model_calls=0)
        write(OUTPUT/'RUN_RECEIPT.json',receipt)
        print(json.dumps(dict(passed=receipt['passed'],output=str(OUTPUT),receipt=identity(OUTPUT/'RUN_RECEIPT.json'))),flush=True)
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
