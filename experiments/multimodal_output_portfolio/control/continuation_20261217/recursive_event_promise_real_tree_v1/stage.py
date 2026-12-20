"""Create one fresh desktop task from saved bytes; no scientific imports or runs."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile
import zlib

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1')
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
PY_SHA = '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'
BANK = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01')
ARCHIVES = {
    'failed59': '/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-xz-20261218-v1/originals_59_failed_prefix.zip.xz'}
PRIOR = '/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1'
BULKS = {'p64':'catalog_hidden_J_p64.json.gz',
         'all_A':'catalog_hidden_J_all_A.json.gz',
         'replay':'replay_hidden_J_unknown_preaction_error_rate.json.gz'}
BULK_INBOX = {role:str(TASK)+'-input-'+name for role,name in BULKS.items()}
START = time.monotonic()
READS, WRITES = {}, {}
OWNED = False
REPORT = {'schema': 'hepta.fixed677d.promise-tree-desktop-staging.v1', 'complete': False,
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
    need(sum(x['bytes'] for x in WRITES.values())+len(body) <= 16 << 20, 'staging total file budget')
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


def unpack_wire(raw):
    wire = parse(raw)
    need(set(wire) == {'schema','compression','compressed','expanded','payload_base64'}
         and wire['schema'] == 'hepta.fixed677d.promise-tree-stage-wire.v1'
         and wire['compression'] == 'zlib-single-stream', 'explicit bounded normal-stdin envelope')
    compressed = base64.b64decode(wire['payload_base64'], validate=True)
    pin = wire['compressed']
    need(type(pin['bytes']) is int and len(compressed) == pin['bytes'] <= 1 << 20
         and sha(compressed) == pin['sha256']
         and hashlib.sha1(b'blob '+str(len(compressed)).encode()+b'\0'+compressed).hexdigest() == pin['git_blob'],
         'complete compressed input identity')
    decoder = zlib.decompressobj()
    expanded = decoder.decompress(compressed, (2 << 20)+1)
    pin = wire['expanded']
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
         and type(pin['bytes']) is int and len(expanded) == pin['bytes'] <= 2 << 20
         and sha(expanded) == pin['sha256']
         and hashlib.sha1(b'blob '+str(len(expanded)).encode()+b'\0'+expanded).hexdigest() == pin['git_blob'],
         'single complete bounded expanded input identity')
    REPORT.update(wire_input_bytes=len(raw), wire_input_sha256=sha(raw),
                  expanded_staging_input=pin, staged_input_original_is_expanded=True)
    return expanded


def prepare(args, input_raw):
    global OWNED
    need(sys.platform == 'linux' and sys.version_info[:3] == (3, 12, 3)
         and str(Path(sys.executable).resolve()) == PYTHON, 'fixed existing desktop carrier')
    config = parse(input_raw)
    need(config['schema'] == 'hepta.fixed677d.promise-tree-desktop-stage-input.v1'
         and config['task_root'] == str(TASK) and config['bank_root'] == str(BANK)
         and config['archive_sources'] == ARCHIVES, 'fixed original sources and fresh task')
    self_path = safe(sys.argv[0])
    self_raw = read(self_path, {'bytes': self_path.lstat().st_size, 'sha256': args.source_sha256}, 65536)
    python_pin = {'path': PYTHON, 'bytes': 8014048, 'sha256': PY_SHA}
    read(PYTHON, python_pin, 16 << 20)
    TASK.mkdir(mode=0o700, exist_ok=False)
    OWNED = True
    write('STAGING_SOURCE.original.py', self_raw, 65536)
    write('STAGING_INPUT.original.json', input_raw, 2 << 20)
    for name in ('tmp', 'home', 'archives', 'evidence', 'sources', 'bank', 'data'):
        (TASK/name).mkdir(mode=0o700, exist_ok=True)
    payloads = config['payloads']
    need(len(payloads) == len({x['name'] for x in payloads}) == 23, 'twenty-three frozen payloads')
    for item in payloads:
        body = base64.b64decode(item['base64'], validate=True)
        cap = (1 << 20) if item['name'] == 'archives/controller_data.zip' else (262144 if item['name'] == 'data/audit.json' else 131072)
        need(len(body) == item['bytes'] <= cap and sha(body) == item['sha256']
             and hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest() == item['git_blob'],
             'complete inline byte identity')
        write(item['name'], body, cap)
    spec = parse(read(TASK/'INPUT.json', config['science_input'], 65536))
    read(TASK/'runner.py', config['runner'], 65536)
    expected = {'runner.py', 'INPUT.json', 'launch.py', 'RUN.json', 'BANK_FILES.json',
                'evidence/runtime_lock.original.json', 'archives/controller_data.zip', 'data/audit.json'}
    expected |= {'evidence/assembly_'+role+'.json' for role in ('report','receipt','manifest','normal')}
    expected |= {'sources/'+name+'.py' for name in spec['sources']}
    need(set(x['name'] for x in payloads) == expected and len(spec['sources']) == 11,
         'only authorized eleven-module staging namespace')
    need(spec['task_root'] == str(TASK) and spec['output_root'] == str(TASK/'run_01')
         and spec['bank_root'] == str(TASK/'bank')
         and set(spec['data']) == {'controller','public_mapping','feature_mapping','exp_cache','archive','audit','real_tree_manifest'},
         'fixed train-only task/data roles')
    for name, item in spec['sources'].items():
        need(item['path'] == str(TASK/'sources'/(name+'.py')), 'fixed module path')
        body = read(item['path'], item, 65536)
        need(hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest() == item['git_blob'],
             'every staged module has original full Git identity')
    need(config['bulk_inbox'] == BULK_INBOX and set(spec['saved_bulk']) == set(BULKS),
         'three fixed prior saved bulk inputs')
    for role,name in BULKS.items():
        pin=spec['saved_bulk'][role]
        need(pin['path'] == str(TASK/'data/saved_menu'/name) and pin['bytes'] <= 1 << 20,
             'one bounded original gzip file per normal upload')
        body=read(BULK_INBOX[role],pin,1 << 20)
        need(hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest() == pin['git_blob'],
             'uploaded original gzip full identity')
        write('data/saved_menu/'+name,body,1 << 20)
    manifest_pin=spec['data']['real_tree_manifest']
    need(manifest_pin['path'] == PRIOR+'/run_01/ARTIFACT_MANIFEST.json', 'original successful tree manifest')
    manifest=parse(read(manifest_pin['path'],manifest_pin))
    rows={row['name']:row for row in manifest['files']}
    need(manifest['complete'] is True and manifest['expected_success_file_count_including_manifest'] == 38
         and len(spec['graphs']) == 22 and sum(row['bytes'] for row in spec['graphs']) == 45538452,
         'prior complete physical graphs')
    for index,row in enumerate(spec['graphs']):
        member=f'graphs/column_{index:02d}.json'
        need(row['member'] == member and row['path'] == PRIOR+'/run_01/'+member
             and {key:row[key] for key in ('bytes','sha256','git_blob')} ==
                 {key:rows[member][key] for key in ('bytes','sha256','git_blob')},
             'closed original physical graph role')
        read(row['path'],row)
    item = spec['data']['archive']
    need(item['path'] == str(TASK/'archives/originals_59_failed_prefix.zip.xz')
         and item['bytes'] == 3961184
         and item['sha256'] == '27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130',
         'only original failed59 transport is copied')
    compressed = read(ARCHIVES['failed59'], item, 4 << 20)
    write('archives/originals_59_failed_prefix.zip.xz', compressed)
    bundle = spec['metadata_bundle']
    need(bundle['path'] == str(TASK/'archives/controller_data.zip') and bundle['bytes'] == 551281
         and bundle['sha256'] == '7a6978477e8756eb8ac333cc77d059357c688a3f2a50aa3f806f3b977e1b0067',
         'fixed four-original metadata bundle')
    body = read(bundle['path'], bundle, 1 << 20)
    selected = {key: spec['data'][key] for key in ('controller','public_mapping','feature_mapping','exp_cache')}
    need(sum(x['bytes'] for x in selected.values()) == 2605046, 'four original expanded byte count')
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        infos = archive.infolist()
        need(len(infos) == len({x.filename for x in infos}) == 4 and not archive.comment
             and {x.filename for x in infos} == {'data/'+key+'.json' for key in selected},
             'exact four-file metadata namespace')
        for info in infos:
            key = info.filename[len('data/'):-len('.json')]
            pin = selected[key]
            need(pin['path'] == str(TASK/info.filename) and not info.is_dir()
                 and not info.flag_bits & 1 and not info.extra and not info.comment
                 and not stat.S_ISLNK(info.external_attr >> 16)
                 and info.compress_type == zipfile.ZIP_DEFLATED and info.file_size == pin['bytes'] <= 4 << 20,
                 'bounded original metadata member')
            raw = archive.read(info)
            need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
                 and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == pin['git_blob'],
                 'complete metadata CRC/SHA/Git identity')
            write(info.filename, raw)
    bank_raw = read(TASK/'BANK_FILES.json', config['bank_files'], 65536)
    bank = parse(bank_raw)
    need(len(bank) == 73 and sum(x['bytes'] for x in bank.values()) == 925649
         and bank['BANK_MANIFEST.json']['sha256'] == '909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c',
         'original train-only73 bank bytes')
    for name, pin in bank.items():
        need(not name.startswith('/') and '..' not in Path(name).parts and '\\' not in name, 'bank relative name')
        write('bank/'+name, read(BANK/name, pin))
    tools = {name: fixed_tool('/usr/bin/'+name) for name in ('systemd-run', 'systemctl')}
    lock = read(TASK/'evidence/runtime_lock.original.json', spec['runtime_lock'], 4096)
    need(sha(lock) == 'd42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623', 'old lock provenance')
    for item in payloads:
        read(TASK/item['name'], item, 1 << 20)
    read(PYTHON, python_pin, 16 << 20)
    environment = {'schema': 'hepta.fixed677d.promise-tree-existing-desktop-runtime.v1', 'complete': True,
        'python_resolved': python_pin, 'carrier_python': sys.version, 'tools': tools,
        'runtime_lock_sha256': sha(lock), 'runner_sha256': config['runner']['sha256'],
        'input_sha256': config['science_input']['sha256'], 'installation_performed': False,
        'model_imports_or_queries': 0, 'torch_runtime_version_checked_here': False,
        'existing_lock_is_provenance_not_complete_backend_identity': True,
        'fresh_complete_conditional_column_laws_still_required': True}
    write('environment.json', encoded(environment), 65536)
    for base, dirs, files in os.walk(TASK, followlinks=False):
        for name in dirs: need(not (Path(base)/name).is_symlink(), 'no staged directory symlink')
        for name in files:
            path = Path(base)/name; rel = path.relative_to(TASK).as_posix()
            need(rel in WRITES, 'no extra staged files'); read(path, WRITES[rel], 4 << 20)
    need(len(WRITES) == 107 and sum(x['bytes'] for x in WRITES.values()) < 16 << 20,
         '107 observed files before final staging report, no extracted59 or dev inputs')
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
        need(len(raw) <= 1 << 20 and sha(raw) == args.input_sha256, 'full frozen normal stdin')
        prepare(args, unpack_wire(raw)); code = 0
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
