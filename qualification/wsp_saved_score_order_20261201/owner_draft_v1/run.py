"""One bounded saved-score comparison. No model, NumPy, exp, or DP import."""
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(raw) > 65536:
        raise ValueError('bounded metadata')
    with path.open('xb') as f:
        if f.write(raw) != len(raw):
            raise OSError('short metadata')
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def whole(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != expected['bytes']:
            raise ValueError('fixed ordinary whole input')
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read(expected['bytes'] + 1)
        after = os.fstat(fd)
        if any(getattr(before, k) != getattr(after, k) for k in
               ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')):
            raise ValueError('input changed during read')
    finally:
        os.close(fd)
    if pin(raw) != expected:
        raise ValueError('whole input SHA')
    return raw


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    request_path, request_sha = sys.argv[1:]
    raw = Path(request_path).read_bytes()
    if pin(raw)['sha256'] != request_sha:
        raise ValueError('frozen request')
    request = json.loads(raw)
    source = Path(__file__).resolve().parent
    if source != Path(request['source_root']).resolve(strict=True):
        raise ValueError('source path')
    p_raw = (source / 'PROTOCOL.json').read_bytes()
    if pin(p_raw)['sha256'] != request['protocol_sha256']:
        raise ValueError('frozen protocol')
    p = json.loads(p_raw)
    if p['status'] != 'FROZEN_FOR_ONE_ORIGINAL_SAVED_SCORE_ORDER' or p['study_identity'] != request['study_identity']:
        raise ValueError('no DRAFT execution')
    for name, expected in p['source_files'].items():
        whole(source / name, expected)
    output = Path(request['output']) / 'science'
    output.mkdir(mode=0o700, exist_ok=False)
    save(output / 'ENTRY.json', {'request_sha256': request_sha, 'protocol_sha256': request['protocol_sha256'],
                                 'entry_cpu_limits': [8, 9], 'body_cpu_seconds': 5,
                                 'body_wall_seconds': 20, 'private_decode_started': False})
    work = {}
    journal_work = {'records_attempted': 0, 'records_written': 0, 'records_fsynced': 0,
                    'bytes_written': 0, 'current_returned_record': None}
    result = {'schema': 'hepta-owned-saved-score-order-result-v1', 'status': 'FAILED',
              'body': None, 'work': work, 'journal_work': journal_work,
              'original_numeric235_status': 'FAILED_UNCHANGED',
              'model_or_head_or_exp_or_DP_calls': 0, 'new_worlds': 0}

    def budget():
        if time.process_time() > 5 or time.monotonic() - START > 20:
            raise TimeoutError('fixed saved-score body budget')

    journal = (output / 'PAIR_JOURNAL.jsonl').open('xb')
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

    def emit(record):
        journal_work['records_attempted'] += 1
        journal_work['current_returned_record'] = record
        encoded = (json.dumps(record, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        if len(encoded) > 65536 or journal_work['bytes_written'] + len(encoded) > 4 << 20:
            raise ValueError('fixed complete journal cap')
        if journal.write(encoded) != len(encoded):
            raise OSError('short journal write')
        journal_work['records_written'] += 1
        journal_work['bytes_written'] += len(encoded)
        journal.flush()
        os.fsync(journal.fileno())
        journal_work['records_fsynced'] += 1
        journal_work['current_returned_record'] = None

    try:
        budget()
        inputs = {role: whole(Path(request['inputs'][role]), expected)
                  for role, expected in p['inputs'].items()}
        sys.path.insert(0, str(source))
        import score_order as S
        if Path(S.__file__).resolve() != source / 'score_order.py':
            raise ValueError('kernel import origin')
        result['private_decode_started'] = True
        body = S.compare_saved(inputs['old'], inputs['new'], inputs['prior'], emit, budget, work)
        result['body'] = body
        budget()
        if not work['completed'] or work['pair_records_emitted'] != 4590:
            raise ValueError('complete fixed family')
        result['status'] = 'COMPLETE'
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)[:2048]}
        try:
            save(output / 'FAILED_RETURNED_PREFIX.json', {'result': result, 'traceback': traceback.format_exc()})
        except BaseException as secondary:
            result['failure_prefix_unavailable'] = type(secondary).__name__
    finally:
        try:
            journal.flush()
            os.fsync(journal.fileno())
            journal.close()
        except BaseException as exc:
            result['status'] = 'FAILED'
            result['journal_close_error'] = type(exc).__name__
        result['self_cpu_prefix_seconds'] = time.process_time()
        result['wall_prefix_seconds'] = time.monotonic() - START
        result['unmeasured_tail'] = 'Final result/write/exit included in outer wait4.'
        save(output / 'RESULT.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
