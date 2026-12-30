"""Bound one frozen exact-head process; retain its failure and resource receipt."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def main():
    request = json.load(sys.stdin)
    source = Path(request['source_root']).resolve(strict=True)
    entry = source/'run_exact_head_bound.py'
    if entry.is_symlink() or sha(entry) != request['entry_sha256']:
        raise ValueError('frozen entry identity mismatch')
    argv = request['argv']
    if not isinstance(argv, list) or any(not isinstance(v, str) for v in argv):
        raise ValueError('argv must contain only strings')
    out = Path(request['out_dir']).resolve()
    if out == source or source in out.parents:
        raise ValueError('output must be outside frozen source')
    flags = {'--input', '--input-manifest', '--protocol', '--source-manifest', '--out',
             '--protocol-sha256', '--source-manifest-sha256'}
    if len(argv) != 14 or set(argv[::2]) != flags:
        raise ValueError('exactly seven complete flags and values are required')
    pairs = dict(zip(argv[::2], argv[1::2]))
    for flag in flags - {'--protocol-sha256', '--source-manifest-sha256'}:
        if not Path(pairs[flag]).is_absolute():
            raise ValueError('all scientific paths must be absolute')
    if Path(pairs['--out']).resolve() != out:
        raise ValueError('scientific output must equal the collected output directory')
    out.mkdir(parents=True, exist_ok=True)
    receipt_path = out/'STAGE_RECEIPT.json'
    names = ['STAGE_RECEIPT.json', 'CHILD_RESOURCE.json', 'stdout.txt', 'stderr.txt']
    if any((out/name).exists() for name in names):
        raise ValueError('preserve the original attempt; output already exists')
    bootstrap = '''import json, resource, runpy, sys
from pathlib import Path
source, entry, argv, out = json.loads(sys.argv[1])
resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024*1024, 4*1024*1024))
with (Path(out)/'CHILD_RESOURCE.json').open('x') as stream:
    json.dump({'limits_before_scientific_imports': True,
               'as_limit': list(resource.getrlimit(resource.RLIMIT_AS)),
               'file_size_limit': list(resource.getrlimit(resource.RLIMIT_FSIZE))}, stream)
sys.path.insert(0, source)
sys.argv = [entry] + argv
runpy.run_path(entry, run_name='__main__')
'''
    env = dict(os.environ)
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        env[name] = '1'
    command = [sys.executable, '-I', '-B', '-c', bootstrap,
               json.dumps([str(source), str(entry), argv, str(out)])]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    result = {'schema': 'hepta.exact_head.stage.v1',
              'entry_sha256_before': sha(entry), 'hard_timeout_seconds': 240,
              'environment_threads': 1, 'status': 'not_started', 'returncode': None}
    with (out/'stdout.txt').open('xb') as stdout, (out/'stderr.txt').open('xb') as stderr:
        try:
            child = subprocess.run(command, env=env, cwd=source, stdout=stdout,
                                   stderr=stderr, timeout=240, check=False)
            result.update(status='completed', returncode=child.returncode)
        except subprocess.TimeoutExpired:
            result['status'] = 'hard_timeout'
        except Exception as error:
            result.update(status='operator_error', error_type=type(error).__name__,
                          error=str(error), traceback=traceback.format_exc())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result['cost'] = {'wall_seconds': time.perf_counter()-started,
                      'child_cpu_user_seconds': after.ru_utime-before.ru_utime,
                      'child_cpu_system_seconds': after.ru_stime-before.ru_stime,
                      'child_peak_rss_kib': after.ru_maxrss}
    try:
        result['entry_sha256_after'] = sha(entry)
    except Exception as error:
        result['entry_sha256_after'] = None
        result['entry_identity_error'] = type(error).__name__+': '+str(error)
    result['entry_identity_unchanged'] = result['entry_sha256_after'] == request['entry_sha256']
    result['artifacts'] = {name: {'bytes': (out/name).stat().st_size, 'sha256': sha(out/name)}
                           for name in ('stdout.txt', 'stderr.txt', 'CHILD_RESOURCE.json')
                           if (out/name).is_file()}
    result['successful'] = (result['status'] == 'completed' and result['returncode'] == 0
                            and result['entry_identity_unchanged'])
    write_new(receipt_path, result)
    print(json.dumps({'status': result['status'], 'successful': result['successful'],
                      'receipt_sha256': sha(receipt_path)}))
    return 0 if result['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
