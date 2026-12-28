"""Metadata only: draft actual point binding, then finalize a root-written review."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-strict-literal-29c21622-v1'
PROFILE = 'ndu.samepoint58.strict-literal-Q192.v1'
KERNEL = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
POINT_JOB = '1a2bd0a8d65-49c7-97b0'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python'


def need(ok, message):
    if not ok: raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(p, cap=4 << 20):
    p = Path(p).absolute()
    need(p.resolve() == p and not p.is_symlink(), 'Exact nonaliased metadata path')
    a = p.stat(); need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap, 'Bounded original')
    raw = p.read_bytes(); z = p.stat()
    need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns)
         == (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns)
         and len(raw) == a.st_size, 'Complete stable metadata bytes')
    return raw


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'Duplicate JSON key'); out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def sync(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def put(root, name, raw):
    p = root / name
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        off = 0
        while off < len(raw):
            n = os.write(fd, raw[off:]); need(n > 0, 'Write progress'); off += n
        os.fsync(fd)
    finally: os.close(fd)
    sync(root); need(read(p) == raw, 'Whole created metadata readback')
    return pin(raw)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source', required=True); p.add_argument('--source-sha', required=True)
    p.add_argument('--point-spec', required=True); p.add_argument('--output', required=True)
    p.add_argument('--review', help='Omit to produce an explicitly unrunnable draft')
    a = p.parse_args()
    root = Path(a.source).absolute(); raw_mf = read(root / 'SOURCE_MANIFEST.json')
    need(pin(raw_mf)['sha256'] == a.source_sha, 'Exact frozen new whole source manifest')
    rows = parse(raw_mf)['files']; need(type(rows) is list and 1 <= len(rows) <= 96, 'Closed source size')
    seen = set()
    for row in rows:
        q = PurePosixPath(row['path'])
        need(not q.is_absolute() and '..' not in q.parts and str(q) == row['path']
             and row['path'] not in seen, 'Unique source names')
        seen.add(row['path']); raw = read(root / row['path'], 16 << 20)
        need(pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}, 'Exact source member')
    point_raw = read(a.point_spec); point = parse(point_raw)
    need(type(point) is dict and set(point) == {'job_id', 'normal', 'binding', 'output_root'}
         and point['job_id'] == POINT_JOB and set(point['normal']) == {'request', 'start', 'status', 'logs'},
         'Actual previously saved 58b6 point descriptor, never a template or reconstructed normal')
    unsigned = {'schema': PROFILE + '.input', 'source_manifest_sha256': a.source_sha,
                'kernel_manifest_sha256': KERNEL, 'point': point}
    expected = {'schema': PROFILE + '.root-review', 'source_manifest_sha256': a.source_sha,
        'input_identity': pin(canonical(unsigned))['sha256'], 'source_math_reviewed': True,
        'new_interval_execution_authorized': True, 'one_original_point_only': True,
        'changes_old_acceptance_or_models': False}
    out = Path(a.output).absolute()
    need(out.parent.is_dir() and out.resolve() == out and not out.exists(), 'Create-only metadata directory')
    out.mkdir(mode=0o700); sync(out.parent)
    put(out, 'POINT_SPEC.original.json', point_raw)
    put(out, 'SOURCE_MANIFEST.original.json', raw_mf)
    if a.review is None:
        review = dict(expected)
        for k in ('source_math_reviewed', 'new_interval_execution_authorized', 'one_original_point_only'):
            review[k] = None
        put(out, 'ROOT_REVIEW.template.json', canonical(review))
        put(out, 'BINDING.draft.json', canonical(dict(unsigned, root_review=None)))
        put(out, 'DRAFT_STATUS.json', canonical({'runnable': False, 'actual_math_calls': 0,
                                                'reason': 'Root review not filled'}))
    else:
        review_raw = read(a.review)
        need(parse(review_raw) == expected, 'Only root-provided actual complete review can finalize')
        review_pin = put(out, 'ROOT_REVIEW.original.json', review_raw)
        binding = dict(unsigned, root_review={'path': REMOTE + '/ROOT_REVIEW.json', **review_pin})
        raw = canonical(binding); bp = put(out, 'BINDING.json', raw)
        request = {'host': 'desktop', 'executable': PYTHON,
            'args': ['-I', '-B', '-u', REMOTE + '/source_package/ENTRY.py', '--source-sha', a.source_sha,
                     '--binding', REMOTE + '/BINDING.json', '--binding-sha', bp['sha256'],
                     '--output', REMOTE + '/first_literal_value_v1'],
            'cwd': REMOTE, 'idempotency_key': 'ndu-samepoint58-strict-literal-29c21622-v1-first',
            'timeout_seconds': 780, 'memory_max_bytes': 2 << 30, 'cpu_quota_percent': 100, 'nice': 15}
        put(out, 'NORMAL_REQUEST.json', canonical(request))
        put(out, 'UPLOAD_PLAN.json', canonical({'root_executes_only': True, 'files': [
            {'local': str(out / 'ROOT_REVIEW.original.json'), 'remote': REMOTE + '/ROOT_REVIEW.json', **review_pin},
            {'local': str(out / 'BINDING.json'), 'remote': REMOTE + '/BINDING.json', **bp}],
            'new_math_calls_here': 0, 'future_job_id': None, 'future_result': None}))
    print(canonical({'metadata_complete': True, 'runnable_request_created': a.review is not None,
                     'output': str(out), 'new_math_calls': 0}).decode().rstrip('\n'))


if __name__ == '__main__':
    main()
