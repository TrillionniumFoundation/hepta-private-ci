"""Execute the one preregistered exact qualification with enforced small limits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bounded_child():
    resource.setrlimit(resource.RLIMIT_CPU, (8,8))
    resource.setrlimit(resource.RLIMIT_AS, (256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,64))
    signal.setitimer(signal.ITIMER_REAL, 15)


def main():
    parser = argparse.ArgumentParser()
    for key in ('protocol','fixture','checkpoint','source-root','output-dir'):
        parser.add_argument('--'+key, type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == protocol['launcher_source']
    qualifier = Path(__file__).with_name('qualify_alias_bound.py')
    assert pin(qualifier.read_bytes()) == protocol['qualification_source']
    args.output_dir.mkdir(parents=True, exist_ok=False)
    result_path = args.output_dir/'RESULT.json'
    stdout_path = args.output_dir/'stdout.log'
    stderr_path = args.output_dir/'stderr.log'
    command = [sys.executable, str(qualifier), '--protocol', str(args.protocol),
               '--fixture', str(args.fixture), '--checkpoint', str(args.checkpoint),
               '--source-root', str(args.source_root), '--result', str(result_path)]
    environment = os.environ.copy()
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    start, coordinator_cpu = time.monotonic(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    error = None
    returncode = None
    try:
        with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, env=environment,
                timeout=15, preexec_fn=bounded_child, check=False)
        returncode = process.returncode
        assert returncode == 0, 'qualification failed; no retry'
        result = json.loads(result_path.read_bytes())
        assert result['status'] == 'PASS' and result['protocol'] == pin(protocol_raw)
    except BaseException as exc:
        error = {'type':type(exc).__name__, 'message':str(exc)}
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {'schema':'hepta-fixed-representation-upper-bound-bounded-run-v1',
        'protocol':pin(protocol_raw),'launcher_source':protocol['launcher_source'],
        'qualification_source':protocol['qualification_source'], 'exit_code':returncode,
        'completed':error is None, 'error':error, 'attempts':1, 'retry':False,
        'wall_seconds':time.monotonic()-start,
        'children_CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        'coordinator_CPU_seconds':time.process_time()-coordinator_cpu,
        'child_max_rss_KiB':after.ru_maxrss,
        'limits':{'CPU_seconds':[8,8],'whole_child_wall_timeout_seconds':15,
                  'child_timer_seconds':15,'AS_bytes':256<<20,'FSIZE_bytes':2<<20},
        'files':{p.name:pin(p.read_bytes()) for p in (result_path,stdout_path,stderr_path) if p.exists()},
        'new_scientific_model_calls':0,'new_v6_data_reads':0}
    with (args.output_dir/'EXECUTION_RECEIPT.json').open('x') as stream:
        json.dump(record,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(record,sort_keys=True),flush=True)
    if error is not None:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
