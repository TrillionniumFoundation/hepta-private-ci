"""Entry for the existing registered private CPU600 protocol; no allocation API."""
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
import zipfile

TASK = 'ndu-nonconcave-global-finite-29c21622-v1'
PROFILE = {'name': 'private-cpu-process-600-as16g-v1', 'wall_seconds': 600,
           'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560, 'address_space_bytes': 16 << 30,
           'file_bytes': 4 << 20, 'nofile': 64, 'core_bytes': 0, 'nice': 15, 'affinity_count': 1,
           'scope': 'scientific-child-process', 'cgroup_enforced': False,
           'aggregate_memory_or_CPU_quota_claimed': False}


def need(ok, code):
    if ok is not True:
        raise ValueError(code)


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'DUPLICATE_KEY')
            result[k] = v
        return result
    def bad(_):
        raise ValueError('NO_FLOAT_METADATA')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=bad, parse_constant=bad)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    need(path.is_absolute() and path == path.resolve(), 'CANONICAL_PRIVATE_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        a = os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_uid == os.geteuid()
             and 0 <= a.st_size <= cap, 'PRIVATE_ORIGINAL')
        raw = stream.read(cap + 1)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_nlink')
        t = [getattr(a, k) for k in fields]
        need(len(raw) == a.st_size and t == [getattr(os.fstat(stream.fileno()), k) for k in fields]
             == [getattr(path.lstat(), k) for k in fields], 'WHOLE_PRIVATE_EOF')
    return raw, t


def main():
    started = time.monotonic_ns()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, 480)
    sys.dont_write_bytecode = True
    work = Path.cwd()
    need(str(work).startswith('/content/') and work == work.resolve(), 'REGISTERED_COLAB_WORK')
    inputs = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    need(inputs.parent == work.parent and {p.name for p in inputs.iterdir()} == {'SOURCE.zip', 'ROOT_REVIEW.json'},
         'EXACT_TWO_PRIVATE_INPUTS')
    archive, archive_token = read(inputs / 'SOURCE.zip', 1 << 20)
    review, review_token = read(inputs / 'ROOT_REVIEW.json', 256 << 10)
    own, own_token = read(Path(__file__).resolve(), 128 << 10)
    att_path = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'])
    need(att_path == work / 'hepta-input-attestation.json', 'ATTESTATION_PLACEMENT')
    att_raw, _ = read(att_path, 128 << 10)
    res_raw, _ = read(work / 'hepta-process-resources.json', 128 << 10)
    att, res, plan = parse(att_raw), parse(res_raw), parse(review)
    need(att['schema'] == 'hepta-colab-private-input-attestation-cpu600-v1'
         and att['router_binding']['task_id'] == TASK and att['input_root'] == str(inputs)
         and att['all_file_bytes_verified_before_child'] is True
         and att['all_file_bytes_unchanged_after_child'] is None, 'INPUT_ATTESTATION')
    expected = [{'name': 'ROOT_REVIEW.json', **pin(review)}, {'name': 'SOURCE.zip', **pin(archive)}]
    need(json.dumps(sorted(att['files'], key=lambda r: r['name']), sort_keys=True) == json.dumps(expected, sort_keys=True)
         and type(att['total_bytes']) is int and att['total_bytes'] == len(archive) + len(review), 'PRIVATE_INPUT_PINS')
    need(res['schema'] == 'hepta-colab-private-process-resource-cpu600-v1'
         and json.dumps(res['profile'], sort_keys=True) == json.dumps(PROFILE, sort_keys=True)
         and res['cgroup_enforced'] is False and res['code_sha256'] == pin(own)['sha256']
         and all(att[k] == res['identity'][k] for k in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')),
         'OFFICIAL_PROCESS_AND_CODE')
    need(plan['route'] == 'colab_private_cpu600' and plan['task'] == TASK, 'ROOT_CLOUD_ROUTE')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        infos = z.infolist()
        need(len(infos) <= 64 and len({i.filename for i in infos}) == len(infos)
             and sum(i.file_size for i in infos) <= 1 << 20 and not z.comment, 'SOURCE_ZIP_CAP')
        bodies = {}
        for i in infos:
            need(not i.is_dir() and i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1
                 and stat.S_ISREG(i.external_attr >> 16) and len(i.filename.encode()) <= 512
                 and len(i.filename.split('/')) <= 8 and '\\' not in i.filename
                 and all(p not in ('', '.', '..') for p in i.filename.split('/')), 'SOURCE_ZIP_MEMBER')
            bodies[i.filename] = z.read(i)
    mf = parse(bodies['SOURCE_MANIFEST.json'])
    need(pin(bodies['SOURCE_MANIFEST.json'])['sha256'] == plan['source_manifest_sha256']
         and set(bodies) == set(mf['files']) | {'SOURCE_MANIFEST.json'}
         and all(json.dumps(pin(bodies[n]), sort_keys=True) == json.dumps(p, sort_keys=True)
                 for n, p in mf['files'].items()) and bodies['COLAB_ENTRY.py'] == own, 'ALL_FROZEN_SOURCE_BYTES')
    stage = work.parent / (TASK + '.source')
    stage.mkdir(mode=0o700)
    for name, raw in sorted(bodies.items()):
        path = stage / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    for path in sorted({stage.parent, stage, *(p.parent for p in stage.rglob('*'))}, key=lambda p: len(p.parts), reverse=True):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    sys.path.insert(0, str(stage))
    import RUN_FINITE
    original_argv = list(sys.argv)
    sys.argv = [str(stage / 'RUN_FINITE.py'), '--out', str(work), '--review', str(inputs / 'ROOT_REVIEW.json'),
                '--review-sha', pin(review)['sha256'], '--source-sha', plan['source_manifest_sha256'],
                '--source-archive', str(inputs / 'SOURCE.zip')]
    admitted = {'input_attestation_json': att_raw.decode(), 'resource_attestation_json': res_raw.decode(),
                'entry_pin': pin(own), 'bootstrap_argv': original_argv,
                'provider_claim': 'registered private CPU600; root still checks official lifecycle and collect'}
    code = RUN_FINITE.main(admitted_cloud=admitted, started_ns=started)
    need(read(inputs / 'SOURCE.zip', 1 << 20) == (archive, archive_token)
         and read(inputs / 'ROOT_REVIEW.json', 256 << 10) == (review, review_token)
         and read(Path(__file__).resolve(), 128 << 10) == (own, own_token), 'BOOTSTRAP_INPUT_SOURCE_AFTER')
    return code


if __name__ == '__main__':
    raise SystemExit(main())
