#!/usr/bin/env python3
"""One benign declared-input roundtrip; no allocation, SDK, model or subprocess."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys

TASK = 'ndu-colab-private-roundtrip-v1'
EXPECTED_INPUT_BYTES = 4096
EXPECTED_INPUT_SHA = '319f1409f4c7645a2f72cde2b6c0945ef42f8fa65f201d853ef95404338d8733'
EXPECTED_MANIFEST_SHA = '745c35bb6ea93ebb08d48b9766c0279ba858515a9cb38166b1e3a7f8bda29f11'


def need(value, code):
    if not value:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def raw_file(path, limit):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'ABSOLUTE_PATH')
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'SYMLINK_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        first = os.fstat(stream.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= limit,
             'REGULAR_BOUNDED_FILE')
        raw = stream.read(limit + 1)
        last = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(len(raw) <= limit and all(getattr(first, k) == getattr(last, k) == getattr(path.lstat(), k)
                                   for k in fields), 'FILE_CHANGED')
    return raw


def save(name, raw):
    need(len(raw) <= 65536, 'OUTPUT_CAP')
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(raw_file(str(Path(name).absolute()), 65536) == raw, 'OUTPUT_READBACK')


def main():
    os.umask(0o077)
    root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    before_raw = raw_file(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'], 65536)
    before = json.loads(before_raw)
    resources_raw = raw_file(str(Path('hepta-process-resources.json').absolute()), 65536)
    resources = json.loads(resources_raw)
    source = raw_file(str(Path(__file__).absolute()), 65536)
    need(before['schema'] == 'hepta-colab-private-input-attestation-v1'
         and before['router_binding']['task_id'] == TASK
         and before['manifest_sha256'] == EXPECTED_MANIFEST_SHA
         and before['all_file_bytes_verified_before_child'] is True
         and before['all_file_bytes_unchanged_after_child'] is None,
         'BEFORE_ATTESTATION')
    expected_file = {'name': 'payload.bin', 'bytes': EXPECTED_INPUT_BYTES, 'sha256': EXPECTED_INPUT_SHA}
    need(before['files'] == [expected_file] and before['total_bytes'] == EXPECTED_INPUT_BYTES
         and before['input_root'] == str(root) and sorted(x.name for x in root.iterdir()) == ['payload.bin'],
         'INPUT_INVENTORY')
    identity = {k: before[k] for k in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')}
    need(resources['schema'] == 'hepta-colab-private-process-resource-v1'
         and resources['identity'] == identity and resources['code_sha256'] == digest(source)
         and resources['pid'] == os.getpid() and resources['cgroup_enforced'] is False,
         'RESOURCE_IDENTITY')
    maxima = {'CPU': (45, 46), 'AS': (1 << 30, 1 << 30), 'FSIZE': (4 << 20, 4 << 20),
              'NOFILE': (64, 64), 'CORE': (0, 0)}
    observed = {}
    for name, upper in maxima.items():
        actual = list(resource.getrlimit(getattr(resource, 'RLIMIT_' + name)))
        need(actual == resources['actual_rlimits'][name]
             and all(type(x) is int and 0 <= x <= y for x, y in zip(actual, upper)), 'CHILD_LIMIT')
        observed[name] = actual
    affinity = sorted(os.sched_getaffinity(0))
    need(affinity == resources['affinity'] and len(affinity) == 1
         and os.nice(0) == resources['nice'] >= 15, 'CHILD_AFFINITY_NICE')
    body = raw_file(root / 'payload.bin', 65536)
    need(len(body) == EXPECTED_INPUT_BYTES and digest(body) == EXPECTED_INPUT_SHA, 'INPUT_BYTE_IDENTITY')
    save('roundtrip.bin', body)
    need(raw_file(root / 'payload.bin', 65536) == body, 'INPUT_UNCHANGED_DURING_PROBE')
    report = {'schema': 'hepta-colab-private-roundtrip-probe-v1', 'complete': True,
              'input': expected_file, 'output': {'name': 'roundtrip.bin', 'bytes': len(body), 'sha256': digest(body)},
              'source_sha256': digest(source), 'identity': identity, 'router_binding': before['router_binding'],
              'before_attestation_sha256': digest(before_raw), 'resource_receipt_sha256': digest(resources_raw),
              'observed_rlimits': observed, 'affinity': affinity, 'nice': os.nice(0),
              'python': sys.version, 'python_executable': sys.executable, 'pid': os.getpid(),
              'same_child_as_resource_receipt': True, 'cgroup_enforced': False,
              'after_child_attestation_required_from_normal_collection': True,
              'cloud_allocation_by_this_source': False, 'model_calls': 0, 'subprocesses': 0}
    save('PROBE.json', json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n')
    print(json.dumps({'complete': True, 'bytes': len(body), 'sha256': digest(body)}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
