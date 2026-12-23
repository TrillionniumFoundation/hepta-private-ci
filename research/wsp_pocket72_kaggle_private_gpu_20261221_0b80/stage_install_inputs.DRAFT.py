"""Create one private installer-input directory. No installation or provider calls."""
import base64
import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import signal
import stat
import sys
import time
import zlib

HOME = Path('/home/qian-qi')
ROOT = HOME / 'wsp0b80-pocket72-kaggle-install-inputs-v1'
OLD_INPUTS = HOME / 'wsp0b80-pocket72-private-t4-sixff-v1' / 'inputs'
OLD_NAMES = ('BASE_MANIFEST.json', 'INPUT_PACK.zip', 'INPUT_PLAN.json',
             'SOURCE_PACK.zip', 'adapter.safetensors', 'candidate.json')
EVENT = 'wsp0b80-pocket72-kaggle-install-inputs-v1'


def need(value, code):
    if not value:
        raise ValueError(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def ancestors(path):
    for item in (path, *path.parents):
        st = item.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid in (0, os.geteuid())
             and not st.st_mode & 0o022, 'FIXED_SAFE_ANCESTORS')


def read(path, wanted, old=False):
    ancestors(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == 1000 and stat.S_IMODE(before.st_mode) == 0o600
             and before.st_size == wanted['bytes'] <= 512 << 10, 'FIXED_PRIVATE_INPUT_STAT')
        blocks = []; count = 0
        while True:
            part = os.read(fd, min(65536, wanted['bytes'] + 1 - count))
            if not part:
                break
            count += len(part); need(count <= wanted['bytes'], 'READ_EXTENT'); blocks.append(part)
        after = os.fstat(fd); raw = b''.join(blocks)
        keys = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
                'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(before, k) == getattr(after, k) for k in keys)
             and pin(raw) == wanted, 'STABLE_COMPLETE_PRIVATE_PIN')
        if old:
            COUNTS['old_input_reads'] += 1; COUNTS['old_input_bytes'] += len(raw)
        else:
            COUNTS['new_readback_reads'] += 1; COUNTS['new_readback_bytes'] += len(raw)
        return raw
    finally:
        os.close(fd)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


COUNTS = {'old_input_reads': 0, 'old_input_bytes': 0,
          'new_readback_reads': 0, 'new_readback_bytes': 0,
          'files_attempted': 0, 'bytes_precharged': 0}


def write_new(path, raw):
    need(path.parent in (ROOT, ROOT / 'install_bundle', ROOT / 'install_bundle' / 'objects')
         and len(raw) <= 512 << 10 and COUNTS['files_attempted'] < 22
         and COUNTS['bytes_precharged'] + len(raw) <= 2 << 20, 'STAGING_WRITE_BUDGET')
    COUNTS['files_attempted'] += 1; COUNTS['bytes_precharged'] += len(raw)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view); need(n > 0, 'WRITE_PROGRESS'); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(path.parent)
    need(read(path, pin(raw)) == raw, 'STAGING_FULL_READBACK')


def main():
    started = time.monotonic(); os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6)); resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20,) * 2); resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); signal.alarm(8)
    need(os.geteuid() == 1000 and Path(pwd.getpwuid(1000).pw_dir) == HOME, 'FIXED_OPERATOR')
    need(len(sys.argv) == 2 and len(sys.argv[1]) == 64, 'CONTROL_ARGUMENTS')
    encoded = sys.stdin.buffer.read((128 << 10) + 1)
    need(len(encoded) <= 128 << 10, 'BOUNDED_STDIN_CONTROL')
    compressed = base64.b64decode(encoded, validate=True)
    need(len(compressed) <= 96 << 10 and pin(compressed)['sha256'] == sys.argv[1], 'COMPRESSED_CONTROL_PIN')
    dec = zlib.decompressobj(); raw = dec.decompress(compressed, (512 << 10) + 1)
    need(len(raw) <= 512 << 10 and dec.eof and not dec.unused_data and not dec.unconsumed_tail,
         'BOUNDED_COMPLETE_CONTROL')
    c = json.loads(raw)
    need(c['event'] == EVENT and c['status'] == 'FROZEN_APPROVED_STAGING_ONCE'
         and tuple(c['old_inputs']) == OLD_NAMES, 'FIXED_STAGING_CONTROL')
    orig = sys.orig_argv; pos = orig.index('-c')
    need(pin(orig[pos + 1].encode()) == c['stager'], 'ACTUAL_COMMAND_SOURCE_PIN')
    plan = base64.b64decode(c['plan_base64'], validate=True)
    installer = base64.b64decode(c['installer_base64'], validate=True)
    need(pin(plan) == c['plan'] and len(plan) <= 65536 and pin(installer) == c['installer']
         and len(installer) <= 65536, 'PLAN_AND_INSTALLER_PINS')
    parsed = json.loads(plan)
    need(parsed['status'] == 'FROZEN_APPROVED_INSTALL_ONCE'
         and parsed['schema'] == 'hepta-kaggle-sixff-create-only-install-v1', 'FROZEN_INSTALL_PLAN')
    rows = parsed['entries']; need(len(rows) == 18, 'EIGHTEEN_INSTALL_OBJECTS')
    wanted = {r['sha256']: {k: r[k] for k in ('bytes', 'sha256')} for r in rows}
    need(len(wanted) == 18 and sum(x['bytes'] for x in wanted.values()) <= 2 << 20, 'UNIQUE_OBJECTS_BUDGET')
    objects = {}
    for name in OLD_NAMES:
        identity = c['old_inputs'][name]
        need(identity['sha256'] in wanted and wanted[identity['sha256']] == identity, 'OLD_INPUT_PLAN_BINDING')
        objects[identity['sha256']] = read(OLD_INPUTS / name, identity, old=True)
    need(len(c['embedded_objects']) == 12, 'EXACT_TWELVE_EMBEDDED_OBJECTS')
    for digest, encoded in c['embedded_objects'].items():
        body = base64.b64decode(encoded, validate=True)
        need(digest not in objects and digest in wanted and pin(body) == wanted[digest], 'EMBEDDED_OBJECT_PIN')
        objects[digest] = body
    need(set(objects) == set(wanted) and COUNTS['old_input_reads'] == 6, 'COMPLETE_OBJECT_CLOSURE')
    ancestors(HOME); need(not ROOT.exists() and not ROOT.is_symlink(), 'NO_REUSE_OR_PARTIAL_RESUME')
    ROOT.mkdir(mode=0o700); sync_dir(HOME)
    failure = None; completed = []
    try:
        for directory in (ROOT / 'install_bundle', ROOT / 'install_bundle' / 'objects'):
            directory.mkdir(mode=0o700); sync_dir(directory.parent)
        write_new(ROOT / 'START.json', jb({'event': EVENT, 'control': pin(raw), 'stager': c['stager'],
            'plan': c['plan'], 'installer': c['installer'], 'provider_auth_GPU_model_calls': 0}))
        write_new(ROOT / 'install_once.py', installer)
        write_new(ROOT / 'install_bundle' / 'INSTALL_PLAN_FROZEN.json', plan)
        for digest, body in sorted(objects.items()):
            write_new(ROOT / 'install_bundle' / 'objects' / digest, body); completed.append(pin(body))
    except BaseException as exc:
        failure = {'class': type(exc).__name__, 'code': str(exc)[:256]}
    result = {'event': EVENT, 'passed': failure is None and len(completed) == 18,
        'failure': failure, 'objects': completed, 'plan': c['plan'], 'installer': c['installer'],
        'counts_before_result': dict(COUNTS), 'old_inputs_written': False, 'release_installation_performed': False,
        'provider_auth_GPU_model_calls': 0, 'partial_stage_resumed_or_removed': False,
        'CPU_before_result': time.process_time(), 'wall_before_result': time.monotonic() - started}
    result_raw = jb(result); write_new(ROOT / 'RESULT.json', result_raw)
    print(jb({'event': EVENT, 'passed': result['passed'], 'result': pin(result_raw), 'counts_after_fsync': COUNTS,
        'CPU_after_fsync': time.process_time(), 'wall_after_fsync': time.monotonic() - started}).decode(), end='', flush=True)
    need(time.process_time() < 5 and time.monotonic() - started < 8, 'POSTFLUSH_BUDGET')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
