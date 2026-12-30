"""Metadata-only: preserve root-reviewed bytes and prepare the exact private manifest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-allocation-early-bounds-colab-29c21622-v1')
TASK = 'ndu-four-modal-allocation-early-bounds-colab-29c21622-v1'
PROFILE = 'ndu.four-modal-allocation.early-bounds.private-colab.v1'
START = time.monotonic()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    if time.monotonic() >= START + 60:
        raise TimeoutError('Finite metadata work')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'Unique metadata field'); out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Finite JSON')))


def read(path, cap):
    check(); path = Path(path)
    need(path.is_absolute() and '..' not in path.parts and all(
         stat.S_ISDIR(os.lstat(p).st_mode) for p in path.parents), 'Real metadata parents')
    before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
         'Bounded complete regular metadata')
    tok = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        need(tok(before) == tok(os.fstat(f.fileno())), 'Exact metadata fd')
        raw = f.read(cap + 1)
        need(len(raw) == before.st_size and f.read(1) == b'' and
             tok(before) == tok(os.fstat(f.fileno())) == tok(os.lstat(path)), 'Whole stable metadata EOF')
    return raw


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw):
    check(); need(len(raw) <= 128 << 10, 'Small complete metadata result')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sync(path.parent); need(read(path, 128 << 10) == raw, 'Durable metadata full readback')
    return pin(raw)


def inventory(source, expected_sha):
    raw = read(source / 'SOURCE_MANIFEST.json', 128 << 10)
    need(pin(raw)['sha256'] == expected_sha, 'Exact complete installed source manifest')
    value = parse(raw)
    paths = list(source.rglob('*'))
    need(len(paths) <= 256 and all(stat.S_ISREG(os.lstat(p).st_mode) or
         stat.S_ISDIR(os.lstat(p).st_mode) for p in paths), 'Finite real installed tree')
    need(set(str(p.relative_to(source)) for p in paths if p.is_file()) ==
         set(value['files']) | {'SOURCE_MANIFEST.json'}, 'Complete installed namespace')
    for name, expected in sorted(value['files'].items()):
        relative = Path(name)
        need(not relative.is_absolute() and '..' not in relative.parts and str(relative) == name,
             'Safe complete source name')
        need(pin(read(source / name, 4 << 20)) == expected, 'All source bytes before metadata')
    return value, pin(raw)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args(); os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 75)); resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124)); signal.setitimer(signal.ITIMER_REAL, 75)
    source = ROOT / 'source_package'
    manifest, mf_pin = inventory(source, args.source_manifest_sha256)
    raw_review = sys.stdin.buffer.read((128 << 10) + 1)
    need(len(raw_review) <= 128 << 10, 'Full exact root review stdin, no truncation')
    review = parse(raw_review)
    template = parse(read(source / 'templates/ROOT_REVIEW.template.json', 128 << 10))
    expected = dict(template)
    expected['passed'] = True; expected['flags'] = {k: True for k in template['flags']}
    expected['carrier_source_manifest'] = mf_pin
    need(review == expected, 'Only root flags and this exact manifest may fill the template')
    mapping = parse(read(source / 'data/PRIVATE_SOURCE_MAPPING.json', 128 << 10))
    for name, relative in mapping.items():
        need(pin(read(source / relative, 128 << 10)) == review['private_sources'][name],
             'Each source mapping complete before any input publication')
    output = ROOT / 'metadata_v1'
    need(not output.exists() and not output.is_symlink(), 'New create-only metadata namespace')
    output.mkdir(mode=0o700); sync(ROOT)
    review_pin = put(output / 'ROOT_REVIEW.json', raw_review)
    rows = [{'name': n, 'path': str(source / p), **review['private_sources'][n]}
            for n, p in sorted(mapping.items())]
    rows.append({'name': 'ROOT_REVIEW.json', 'path': str(output / 'ROOT_REVIEW.json'), **review_pin})
    private = {'schema': 'hepta-private-input-manifest-v1', 'is_private': True,
               'license_name': 'Task-Owned-Private', 'owning_task': TASK,
               'total_bytes': sum(r['bytes'] for r in rows), 'files': rows}
    need(len(rows) <= 16 and private['total_bytes'] <= 8 << 20, 'Original private CPU600 input cap')
    private_pin = put(output / 'PRIVATE_MANIFEST.json', encoded(private))
    _, after = inventory(source, args.source_manifest_sha256)
    need(after == mf_pin, 'Whole installed source remains unchanged')
    result = {'schema': PROFILE + '.private-input-metadata', 'passed': True,
              'source_manifest': mf_pin, 'root_review': review_pin, 'private_manifest': private_pin,
              'private_files': rows, 'private_bytes': sum(r['bytes'] for r in rows),
              'new_sampler_checker_model_or_cloud_calls': 0, 'actual_execution': None}
    result_pin = put(output / 'RESULT.json', encoded(result))
    check(); print(json.dumps({'passed': True, 'result': result_pin, 'private_manifest': private_pin}), flush=True)
    check(); os._exit(0)


if __name__ == '__main__':
    main()
