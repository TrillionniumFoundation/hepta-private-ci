"""Fetch the three fixed public B-W01 evaluation files after all six candidates exist."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
TASK = ROOT.parent
GEN = TASK / 'generation_v2'
START, CPU = time.monotonic(), time.process_time()
PHASE = 'binding'
HTTP = None


def sha(b): return hashlib.sha256(b).hexdigest()


def require(ok, message):
    if not ok: raise RuntimeError(message)


def save(name, value):
    body = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with (ROOT / name).open('xb') as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path': name, 'bytes': len(body), 'sha256': sha(body)}


def main():
    global PHASE, HTTP
    lock_body = (ROOT / 'SOURCE_LOCK.json').read_bytes()
    require(len(sys.argv) == 2 and sha(lock_body) == sys.argv[1], 'external evaluation source lock')
    lock = json.loads(lock_body)
    bodies = {}
    for name, meta in lock['files'].items():
        b = (ROOT / name).read_bytes()
        require(len(b) == meta['bytes'] and sha(b) == meta['sha256'], 'evaluation source identity ' + name)
        bodies[name] = b
    protocol = json.loads(bodies['EVALUATION_PROTOCOL.json'])
    gen_body = (GEN / 'GENERATION_RESULT.json').read_bytes()
    require(sha(gen_body) == protocol['generation_result_sha256'], 'all-candidate generation receipt')
    generation = json.loads(gen_body)
    require(generation['status'] == 'COMPLETE_ALL_CANDIDATES_FROZEN' and
            [a['arm'] for a in generation['arms']] == protocol['all_arms_in_order'], 'frozen full roster')
    require(not generation['evaluation_or_scoring_file_bodies_accessed'], 'generation had no scoring bodies')
    for arm in generation['arms']:
        p = Path(arm['candidate']['path'])
        require(not p.is_absolute() and p.parts[0] == 'private' and '..' not in p.parts, 'private candidate path')
        b = (GEN / p).read_bytes()
        require(len(b) == arm['candidate']['bytes'] and sha(b) == arm['candidate']['sha256'], 'frozen candidate ' + arm['arm'])
    index_bytes = (TASK / 'ASSET_INDEX.json').read_bytes()
    require(sha(index_bytes) == protocol['asset_index_sha256'], 'previous five-file object index')
    index = json.loads(index_bytes)
    require(index['revision'] == protocol['dataset_revision'], 'dataset revision')
    save('DOWNLOAD_STARTED.json', {'schema': 'msp-bw01-evaluation-intake-start-v1',
         'source_lock_sha256': sha(lock_body), 'generation_result_sha256': sha(gen_body),
         'epoch_ns': time.time_ns(), 'pid': os.getpid(), 'fitting_already_complete': True})
    (ROOT / 'assets').mkdir(mode=0o700)
    http = types.ModuleType('bound_http_io')
    HTTP = http
    http.__file__ = str(ROOT / 'http_io.py')
    exec(compile(bodies['http_io.py'], http.__file__, 'exec'), http.__dict__)
    http.ROOT = ROOT
    PHASE = 'download_fixed_public_evaluation_files'
    assets = []
    for path, name in protocol['download_paths_in_order']:
        info = index['files'][path]
        url = 'https://huggingface.co/datasets/' + index['repository'] + '/resolve/' + index['revision'] + '/' + path
        http.get(url, 'assets/' + name, info['size'], exact_size=info['size'], identity=info)
        assets.append(http.FETCHES[-1]['artifact'])
    require(len(http.FETCHES) == 3, 'fixed three-file intake count')
    result = {'schema': 'msp-bw01-evaluation-intake-result-v1', 'status': 'COMPLETE_PUBLIC_EVALUATION_INPUTS',
              'source_lock_sha256': sha(lock_body), 'generation_result_sha256': sha(gen_body),
              'asset_index_sha256': sha(index_bytes), 'revision': index['revision'],
              'assets': assets, 'fetches': http.FETCHES, 'model_execution': False,
              'scope': 'Already-public original benchmark; not a new blind holdout',
              'cost': {'wall_seconds': time.monotonic() - START, 'process_cpu_seconds': time.process_time() - CPU,
                       'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    receipt = save('DOWNLOAD_RESULT.json', result)
    print(json.dumps({'status': result['status'], 'result': receipt, 'assets': assets}, sort_keys=True), flush=True)


def alarm(signum, frame): raise TimeoutError('fixed evaluation intake deadline')


if __name__ == '__main__':
    signal.signal(signal.SIGALRM, alarm); signal.alarm(90)
    try: main()
    except BaseException as e:
        signal.alarm(0)
        receipt = save('DOWNLOAD_FAILURE.json', {'status': 'FAILED_PUBLIC_EVALUATION_INTAKE',
            'phase': PHASE, 'error_type': type(e).__name__, 'message': str(e), 'traceback': traceback.format_exc(),
            'fetches': getattr(HTTP, 'FETCHES', []),
            'model_execution': False, 'wall_seconds': time.monotonic() - START})
        print(json.dumps({'status': 'FAILED', 'failure': receipt, 'message': str(e)}, sort_keys=True), flush=True)
        raise
    finally: signal.alarm(0)
