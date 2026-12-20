"""Create one fresh desktop task from saved bytes; no scientific imports or runs."""
import argparse
import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1')
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
PY_SHA = '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'
BANK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01')
ARCHIVES = {
    'failed59': '/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-xz-20261218-v1/originals_59_failed_prefix.zip.xz',
    'recovery44': '/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-recovery44-xz-20261218-v1/originals_44_recovery.zip.xz'}
START = time.monotonic()
READS, WRITES = {}, {}
OWNED = False
REPORT = {'schema': 'hepta.shared-audio-fixed55-desktop-staging.v1', 'complete': False,
          'model_imports_or_queries': 0, 'subprocesses': 0, 'installation_performed': False,
          'development_archive_decompressed': False, 'scientific_entry_started': False}


def need(ok, message):
    if not ok: raise ValueError(message)


def clock():
    need(time.monotonic()-START < 100, 'fixed data staging work deadline')


def sha(body): return hashlib.sha256(body).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def parse(body):
    def unique(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'duplicate JSON key'); value[key] = item
        return value
    return json.loads(body, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def safe(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute canonical path')
    for item in [path]+list(path.parents):
        need(not item.is_symlink(), 'no symlink in fixed paths')
    return path


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_mode, info.st_nlink)


def read(path, pin, cap=4 << 20):
    clock(); path = safe(path)
    need(type(pin['bytes']) is int and 0 <= pin['bytes'] <= cap, 'bounded saved input')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin['bytes']
             and before.st_nlink == 1, 'regular single-link input at exact size')
        body = stream.read(pin['bytes']+1); after = os.fstat(stream.fileno())
    need(stamp(before) == stamp(after) == stamp(path.lstat()) and len(body) == pin['bytes']
         and sha(body) == pin['sha256'], 'same-fd seven-stat and full original SHA')
    row = {'bytes': len(body), 'sha256': sha(body), 'version': list(map(str, stamp(after)))}
    need(READS.setdefault(str(path), row) == row, 'fixed source unchanged between reads')
    return body


def write(name, body, cap=4 << 20, final=False):
    if not final: clock()
    path = safe(TASK/name)
    need(Path(name).as_posix() == name and not Path(name).is_absolute() and '..' not in Path(name).parts
         and TASK in path.parents and name not in WRITES and type(body) is bytes and len(body) <= cap,
         'bounded create-only private output')
    need(sum(x['bytes'] for x in WRITES.values())+len(body) <= 40 << 20, 'staging total file budget')
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(body); stream.flush(); os.fsync(stream.fileno())
    pin = {'bytes': len(body), 'sha256': sha(body)}
    if not final: need(read(path, pin, cap) == body, 'full staged byte readback')
    WRITES[name] = pin
    return pin


def fixed_tool(path):
    path = safe(path); length = path.lstat().st_size
    need(0 < length <= 4 << 20, 'bounded systemd client binary')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream: body = stream.read(length+1)
    pin = {'path': str(path), 'bytes': length, 'sha256': sha(body)}
    need(read(path, pin) == body, 'fresh tool identity is stable, not assumed from package version')
    return pin


def extract_failed(spec, compressed):
    item = spec['archives']['failed59']
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    raw = decoder.decompress(compressed, max_length=item['zip_bytes']+1)
    need(decoder.eof and not decoder.unused_data and len(raw) == item['zip_bytes']
         and sha(raw) == item['zip_sha256'], 'fixed59 XZ single stream and whole ZIP SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == len({i.filename for i in infos}) == 59 and not archive.comment
             and {i.filename for i in infos} == set(item['files']), 'exact failed59 namespace')
        for info in infos:
            clock(); name = info.filename; pin = item['files'][name]
            need(not info.is_dir() and not name.startswith('/') and '..' not in Path(name).parts
                 and '\\' not in name and not info.flag_bits & 1 and not info.extra and not info.comment
                 and not stat.S_ISLNK(info.external_attr >> 16) and info.compress_type == zipfile.ZIP_STORED
                 and info.file_size == pin['bytes'] <= 4 << 20, 'bounded regular stored member')
            body = archive.read(info)
            need(len(body) == pin['bytes'] and sha(body) == pin['sha256'], 'original59 CRC/SHA')
            write('failed59/'+name, body)
    need(sum(x['bytes'] for x in item['files'].values()) == item['business_bytes'], 'all59 total')


def prepare(args, input_raw):
    global OWNED
    need(sys.platform == 'linux' and sys.version_info[:3] == (3, 12, 3)
         and str(Path(sys.executable).resolve()) == PYTHON, 'fixed existing desktop carrier')
    config = parse(input_raw)
    need(config['schema'] == 'hepta.shared-audio-fixed55-desktop-stage-input.v1'
         and config['task_root'] == str(TASK) and config['bank_root'] == str(BANK)
         and config['archive_sources'] == ARCHIVES, 'fixed original sources and fresh task')
    self_path = safe(sys.argv[0])
    self_raw = read(self_path, {'bytes': self_path.lstat().st_size, 'sha256': args.source_sha256}, 65536)
    python_pin = {'path': PYTHON, 'bytes': 8014048, 'sha256': PY_SHA}
    read(PYTHON, python_pin, 16 << 20)
    TASK.mkdir(mode=0o700, exist_ok=False)
    OWNED = True
    write('STAGING_SOURCE.original.py', self_raw, 65536)
    write('STAGING_INPUT.original.json', input_raw, 1 << 20)
    for name in ('tmp', 'home', 'archives', 'evidence', 'sources', 'bank'):
        (TASK/name).mkdir(mode=0o700, exist_ok=True)
    payloads = config['payloads']
    need(len(payloads) == len({x['name'] for x in payloads}) == 23, 'twenty-three frozen small payloads')
    for item in payloads:
        body = base64.b64decode(item['base64'], validate=True)
        need(len(body) == item['bytes'] <= 131072 and sha(body) == item['sha256'], 'complete inline byte identity')
        write(item['name'], body, 131072)
    spec = parse(read(TASK/'INPUT.json', config['science_input'], 65536))
    read(TASK/'runner.py', config['runner'], 98304)
    expected = {'runner.py', 'INPUT.json', 'launch.py', 'RUN.json', 'BANK_FILES.json',
                'sources/audio_bias_exact.py', 'evidence/runtime_lock.original.json'}
    expected |= {str(Path(x['path']).relative_to(TASK)) for x in spec['roles'].values()
                 if x['carrier'] == 'engineering'}
    need(set(x['name'] for x in payloads) == expected, 'only the exact authorized staging namespace')
    need(spec['task_root'] == str(TASK) and spec['output_root'] == str(TASK/'run_01')
         and len(spec['roles']) == 68 and sum(x['bytes'] for x in spec['roles'].values()) == 20294471,
         'fixed55 original64 plus four saved-data evidence roles')
    for key, item in spec['archives'].items():
        compressed = read(ARCHIVES[key], item, 8 << 20)
        write(str(Path(item['path']).relative_to(TASK)), compressed, 8 << 20)
        if key == 'failed59': extract_failed(spec, compressed)
    bank_raw = read(TASK/'BANK_FILES.json', config['bank_files'], 65536)
    bank = parse(bank_raw)
    need(len(bank) == 145 and sum(x['bytes'] for x in bank.values()) == 1789527, 'original145 bank bytes')
    for name, pin in bank.items():
        need(not name.startswith('/') and '..' not in Path(name).parts and '\\' not in name, 'bank relative name')
        write('bank/'+name, read(BANK/name, pin))
    tools = {name: fixed_tool('/usr/bin/'+name) for name in ('systemd-run', 'systemctl')}
    lock = read(TASK/'evidence/runtime_lock.original.json', spec['runtime_lock'], 4096)
    need(sha(lock) == 'd42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623', 'old lock provenance')
    for item in payloads:
        read(TASK/item['name'], item, 131072)
    read(PYTHON, python_pin, 16 << 20)
    environment = {'schema': 'hepta.shared-audio-fixed55-existing-desktop-runtime.v1', 'complete': True,
        'python_resolved': python_pin, 'carrier_python': sys.version, 'tools': tools,
        'runtime_lock_sha256': sha(lock), 'runner_sha256': config['runner']['sha256'],
        'input_sha256': config['science_input']['sha256'], 'installation_performed': False,
        'model_imports_or_queries': 0, 'torch_runtime_version_checked_here': False,
        'existing_lock_is_provenance_not_complete_backend_identity': True,
        'fresh_full_baseline_required_before_saved_word_installation': True}
    write('environment.json', encoded(environment), 65536)
    for base, dirs, files in os.walk(TASK, followlinks=False):
        for name in dirs: need(not (Path(base)/name).is_symlink(), 'no staged directory symlink')
        for name in files:
            path = Path(base)/name; rel = path.relative_to(TASK).as_posix()
            need(rel in WRITES, 'no extra staged files'); read(path, WRITES[rel], 8 << 20)
    need(len(WRITES) < 256 and sum(x['bytes'] for x in WRITES.values()) < 40 << 20, 'bounded staged inventory')
    REPORT.update(complete=True, runner=config['runner'], science_input=config['science_input'],
        originals=READS, staged_files=WRITES.copy(), staged_count_before_report=len(WRITES),
        staged_bytes_before_report=sum(x['bytes'] for x in WRITES.values()),
        runtime_versions_still_require_scientific_admission=True, input_snapshot_atomicity_claimed=False)


def alarm(signum, frame): raise TimeoutError('bounded pure-data staging alarm')


def main():
    code = 1
    try:
        p = argparse.ArgumentParser(); p.add_argument('--source-sha256', required=True)
        p.add_argument('--input-sha256', required=True); args = p.parse_args()
        for kind, soft, hard in ((resource.RLIMIT_AS, 256 << 20, 256 << 20),
             (resource.RLIMIT_CPU, 100, 101), (resource.RLIMIT_NOFILE, 64, 64),
             (resource.RLIMIT_CORE, 0, 0), (resource.RLIMIT_FSIZE, 8 << 20, 8 << 20)):
            old = resource.getrlimit(kind)
            ceiling = hard if old[1] == resource.RLIM_INFINITY else min(old[1], hard)
            lower_soft = soft if old[0] == resource.RLIM_INFINITY else min(old[0], soft)
            resource.setrlimit(kind, (min(lower_soft, ceiling), ceiling))
        need(os.nice(0) <= 15, 'nice cannot be raised'); os.nice(15-os.nice(0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        signal.signal(signal.SIGALRM, alarm); signal.alarm(110)
        raw = sys.stdin.buffer.read((1 << 20)+1)
        need(len(raw) <= 1 << 20 and sha(raw) == args.input_sha256, 'full frozen staging stdin')
        prepare(args, raw); code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048])
    finally:
        REPORT.update(exit_code=code, wall_seconds=time.monotonic()-START,
            self_cpu_seconds=time.process_time(), self_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            no_scientific_admission_claimed=True, existing_prefix_never_reused=True)
        try:
            if OWNED and 'STAGING.json' not in WRITES:
                write('STAGING.json', encoded(REPORT), 262144, final=True)
        except BaseException as exc:
            code = 2; print(json.dumps({'publication_error': type(exc).__name__, 'complete': False}))
        signal.alarm(0)
        print(json.dumps({'schema': REPORT['schema'], 'complete': REPORT['complete'] and code == 0,
                          'exit_code': code, 'failure': REPORT.get('exception')}, sort_keys=True))
    raise SystemExit(code)


if __name__ == '__main__': main()
