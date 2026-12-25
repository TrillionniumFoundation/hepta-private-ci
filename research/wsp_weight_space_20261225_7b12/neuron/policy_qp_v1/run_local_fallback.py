"""One same-source fallback after the recorded formal qiqian plan rejection."""
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    started = time.monotonic()
    build = c.load(HERE/'BUILD_RECEIPT.json')
    raw_source = c.read(HERE/'SOURCE.py',build['source'])
    raw_input = c.read(Path(build['input_local_path']),build['input'])
    rejection_raw = c.read(HERE/'cloud_attempt'/'PLAN_REJECTION.json')
    rejection = json.loads(c.load(HERE/'cloud_attempt'/'PLAN_REJECTION.json')['content'][0]['text'].split('|',1)[1])
    assert rejection['ok'] is False and rejection['error']['code'] == 'NO_READY_ACCOUNT'
    candidates = rejection['error']['details']['evaluation']['candidates']
    assert len(candidates) == 1 and candidates[0]['account'] == 'qiqian' and not candidates[0]['ready']
    assert 'EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING' in candidates[0]['blockers']
    output = Path('/tmp/wsp-policy159-qp-local-7b12-v1')
    output.mkdir(mode=0o700,exist_ok=False)
    work,inputs = output/'work',output/'inputs'
    work.mkdir(mode=0o700);inputs.mkdir(mode=0o700)
    c.save(work,'SOURCE.py',raw_source,binary=True)
    c.save(inputs,'QP_INPUT.private.zip',raw_input,binary=True)
    os.chmod(inputs/'QP_INPUT.private.zip',0o600)
    intent = dict(schema='hepta-policy159-qp-local-fallback-intent-v1',
        backend='LOCAL_FALLBACK_AFTER_FORMAL_QIQIAN_NO_READY_ACCOUNT',source=build['source'],input=build['input'],
        scientific_protocol=build['scientific_protocol'],cloud_plan_rejection=c.pin(rejection_raw),
        cloud_scientific_submissions=0,cloud_resources_owned_by_this_request=0,
        unchanged_scientific_source=True,request_id='wsp25-7b12-policy159-teacher-qp-v1',
        output=str(output),limits=dict(CPU_soft=550,CPU_hard=560,wall=600,AS=16*1024**3,
            file=4*1024**2,nofile=64,affinity_count=1,nice=15),
        state='not_started',wrapper_source=c.pin(c.read(Path(__file__))))
    c.save(output,'RUN_INTENT.json',intent)
    c.save(HERE,'LOCAL_RUN_INTENT.json',intent)

    def limits():
        os.setsid()
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        os.nice(15)
        resource.setrlimit(resource.RLIMIT_CPU,(550,560))
        resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))

    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (output/'stdout.log').open('xb') as stdout,(output/'stderr.log').open('xb') as stderr:
        process = subprocess.Popen([sys.executable,'SOURCE.py'],cwd=work,stdout=stdout,stderr=stderr,preexec_fn=limits)
        forced = False
        try:
            code = process.wait(timeout=600)
        except subprocess.TimeoutExpired:
            forced = True
            os.killpg(process.pid,signal.SIGTERM)
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);code = process.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    assert c.read(work/'SOURCE.py') == raw_source and c.read(inputs/'QP_INPUT.private.zip') == raw_input
    artifacts = {}
    for name in ('QP_EVIDENCE.private.zip','SUMMARY.json'):
        if (work/name).exists():
            artifacts[name] = c.pin(c.read(work/name))
    summary = c.load(work/'SUMMARY.json') if (work/'SUMMARY.json').exists() else None
    receipt = dict(schema='hepta-policy159-qp-local-execution-v1',returncode=code,forced_wall_termination=forced,
        child_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        wall_seconds=time.monotonic()-started,peak_child_rss_kib=after.ru_maxrss,
        scientific_completed=bool(summary and summary.get('completed')),artifacts=artifacts,
        intent=c.pin(c.read(output/'RUN_INTENT.json')),input_unchanged=True,source_unchanged=True,
        cloud_scientific_submissions=0,output=str(output))
    c.save(output,'EXECUTION_RECEIPT.json',receipt)
    c.save(HERE,'LOCAL_EXECUTION_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode(),flush=True)


if __name__ == '__main__':
    main()
