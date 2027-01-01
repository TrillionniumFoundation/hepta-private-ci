"""Create one private wheel overlay; no Torch/native extension/model import.

Only the newly verified pure-Python packaging utility is imported to validate
wheel tags, versions, markers and dependency closure. No pip or .pth execution.
"""
import base64
import csv
import email
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import signal
import stat
import sys
import sysconfig
import time
import zipfile

EVENT = 'wsp0b80-pocket72-rog-cpu-wheel-install-v3'
ROOT = Path('/home/qian-qi') / EVENT
DOWNLOAD = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-completion-v1')
PRIOR = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-download-v1')


def need(ok, code):
    if not ok: raise ValueError(code)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def jb(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def stable(a, b):
    return all(getattr(a, k) == getattr(b, k) for k in
               ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_mtime_ns', 'st_ctime_ns'))


def read_pin(path, pin, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid in (0, 1000) and not before.st_mode & 0o022
             and before.st_size == pin['bytes'] <= cap, 'PINNED_REGULAR_INPUT')
        raw = stream.read(cap + 1); after = os.fstat(stream.fileno())
    need(stable(before, after) and len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'PINNED_INPUT_BYTES')
    return raw


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def save(name, value):
    raw = value if isinstance(value, bytes) else jb(value)
    need(Path(name).name == name and len(raw) <= 8 << 20, 'METADATA_CAP')
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as out: out.write(raw); out.flush(); os.fsync(out.fileno())
    return {'name': name, 'bytes': len(raw), 'sha256': sha(raw)}


def relative(name):
    rel = PurePosixPath(name)
    need(name and not rel.is_absolute() and '..' not in rel.parts and '\\' not in name and '\x00' not in name
         and len(name) <= 512 and 1 <= len(rel.parts) <= 16, 'WHEEL_RELATIVE_PATH')
    if rel.parts[0].endswith('.data'):
        if name == 'sympy-1.14.0.data/data/share/man/man1/isympy.1':
            return rel  # Preserve this fixed documentation file inert under the private site.
        need(len(rel.parts) >= 3 and rel.parts[1] in ('purelib', 'platlib'), 'UNSUPPORTED_WHEEL_DATA_SCHEME')
        rel = PurePosixPath(*rel.parts[2:])
    return rel


def alarm(*_): raise TimeoutError('INSTALL_WALL_BUDGET')


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (384 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, alarm); signal.alarm(45)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    need(len(sys.argv) == 2 and sys.flags.no_site and os.geteuid() == 1000, 'OPERATOR_NO_SITE_ARGV')
    raw = base64.b64decode(sys.argv[1], validate=True); need(len(raw) <= 32768, 'PROTOCOL_CAP')
    p = json.loads(raw); source = sys.orig_argv[sys.orig_argv.index('-c') + 1].encode()
    need(p['event'] == EVENT and p['status'] == 'FROZEN_APPROVED_ONCE'
         and p['source'] == {'bytes': len(source), 'sha256': sha(source)}, 'FROZEN_SOURCE')
    need(sys.version_info[:3] == (3, 14, 4) and not sysconfig.get_config_var('Py_GIL_DISABLED')
         and platform.machine() == 'x86_64' and sys.platform == 'linux', 'CP314_LINUX_X86_64_GIL')
    os.umask(0o077); ROOT.mkdir(mode=0o700, exist_ok=False); fsync_dir(ROOT.parent)
    save('SOURCE.py', source); save('PROTOCOL.json', raw)
    ledger = {'wheel_reads_started': 0, 'wheel_reads_returned': 0, 'wheel_bytes_verified': 0,
              'members_declared': 0, 'members_written': 0, 'expanded_bytes_declared': 0,
              'expanded_bytes_written': 0, 'packaging_utility_import_attempts': 0,
              'packaging_utility_import_returned': 0, 'Torch_or_native_target_imports': 0,
              'network_calls': 0, 'models': 0, 'pip_or_build_backend_calls': 0, 'pth_executions': 0}
    save('START.json', {'event': EVENT, 'ledger': ledger})
    manifest = []; metadata = {}; wheels_metadata = {}; failure = None; inert_pth = []
    try:
        result_raw = read_pin(DOWNLOAD / 'RESULT.json', p['download_result'], 128 << 10)
        result = json.loads(result_raw)
        need(result['complete'] is True and result['failure'] is None
             and result['event'] == DOWNLOAD.name and result['protocol_sha256'] == p['download_protocol_sha256']
             and result['ledger']['objects_completed'] == 37
             and result['closure_is_two_distinct_events'] is True and result['prior_failure_retained'] is True
             and result['prior_event_stays_failed'] == PRIOR.name
             and result['prior_failed_result_pin'] == p['prior_failed_result'], 'COMPLETE_TWO_EVENT_PUBLIC_CLOSURE')
        locations = {row['name']: row['path'] for row in result['objects']}
        need(len(locations) == len(result['objects']) == 37
             and all(Path(path) in (DOWNLOAD / name, PRIOR / name) for name,path in locations.items()),
             'EXACT_TWO_ROOT_ARTIFACT_LOCATIONS')
        lock_raw = read_pin(DOWNLOAD / 'DEPENDENCY_LOCK.json', p['dependency_lock'], 128 << 10)
        lock = json.loads(lock_raw); save('DEPENDENCY_LOCK.json', lock_raw)
        need(lock['wheel_count'] == 32 and len(lock['wheels']) == 32 and lock['wheel_bytes'] == 36450525,
             'FIXED_WHEEL_SCOPE')
        free = os.statvfs(ROOT); need(free.f_bavail * free.f_frsize >= 1 << 30, 'INSTALL_DISK_RESERVE')
        site = ROOT / 'site'; site.mkdir(mode=0o700)
        targets = set(); directories = {site}; csv.field_size_limit(4096)
        for wheel in lock['wheels']:
            name = wheel['name']; path = Path(locations['wheels/' + wheel['filename']])
            ledger['wheel_reads_started'] += 1
            body = read_pin(path, wheel, 16 << 20)
            ledger['wheel_bytes_verified'] += len(body); ledger['wheel_reads_returned'] += 1
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                rows = archive.infolist(); need(len(rows) <= 12000, 'WHEEL_MEMBER_COUNT')
                names = [row.filename for row in rows]; need(len(set(names)) == len(names), 'WHEEL_DUPLICATE_NAME')
                files = [row for row in rows if not row.is_dir()]
                ledger['members_declared'] += len(files)
                ledger['expanded_bytes_declared'] += sum(row.file_size for row in files)
                need(ledger['members_declared'] <= 20000 and ledger['expanded_bytes_declared'] <= 256 << 20,
                     'INSTALL_PRECHARGED_TOTAL_CAP')
                for row in rows:
                    relative(row.filename)
                    mode = row.external_attr >> 16
                    need(not row.flag_bits & 1 and row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                         and (stat.S_IFMT(mode) in (0, stat.S_IFDIR) if row.is_dir()
                              else stat.S_IFMT(mode) in (0, stat.S_IFREG))
                         and row.file_size <= 32 << 20, 'WHEEL_MEMBER_TYPE_OR_SIZE')
                # Nested vendored dist-info files remain in the root RECORD namespace.
                root_info = '-'.join(wheel['filename'].split('-')[:2]) + '.dist-info/'
                records = [row for row in files if row.filename == root_info + 'RECORD']
                metas = [row for row in files if row.filename == root_info + 'METADATA']
                whls = [row for row in files if row.filename == root_info + 'WHEEL']
                need(len(records) == len(metas) == len(whls) == 1 and records[0].file_size <= 4 << 20
                     and metas[0].file_size <= 512 << 10 and whls[0].file_size <= 16384, 'WHEEL_METADATA_AXIS')
                record = {}
                for entry in csv.reader(io.StringIO(archive.read(records[0]).decode('utf-8'))):
                    need(len(entry) == 3 and entry[0] not in record, 'RECORD_ROW_UNIQUE')
                    record[entry[0]] = entry[1:]
                need(set(record) == {row.filename for row in files}, 'RECORD_COMPLETE_NAMESPACE')
                metadata[name] = archive.read(metas[0]); wheels_metadata[name] = archive.read(whls[0])
                for row in files:
                    rel = relative(row.filename); target_name = str(rel)
                    need(target_name not in targets, 'CROSS_WHEEL_COLLISION'); targets.add(target_name)
                    target = site.joinpath(*rel.parts)
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    parent = target.parent
                    while parent != ROOT:
                        directories.add(parent); parent = parent.parent
                    need(len(directories) <= 10000, 'INSTALL_DIRECTORY_CAP')
                    entry_hash, entry_size = record[row.filename]
                    if row.filename == records[0].filename:
                        need(entry_hash == entry_size == '', 'RECORD_SELF_EMPTY')
                    else:
                        need(entry_hash.startswith('sha256=') and entry_size.isdecimal()
                             and int(entry_size) == row.file_size, 'RECORD_DIGEST_AND_EXTENT')
                    h = hashlib.sha256(); count = 0
                    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                    with os.fdopen(fd, 'wb') as out, archive.open(row) as member:
                        while True:
                            block = member.read(min(65536, row.file_size - count + 1))
                            if not block: break
                            count += len(block); need(count <= row.file_size, 'MEMBER_OVERSIZE')
                            out.write(block); h.update(block); ledger['expanded_bytes_written'] += len(block)
                        out.flush(); os.fsync(out.fileno())
                    need(count == row.file_size, 'MEMBER_SHORT')
                    if entry_hash:
                        observed = base64.urlsafe_b64encode(h.digest()).rstrip(b'=').decode()
                        need(observed == entry_hash[7:], 'RECORD_CONTENT_DIGEST')
                    ledger['members_written'] += 1
                    manifest.append({'name': target_name, 'bytes': count, 'sha256': h.hexdigest(), 'wheel': name})
                    if target.suffix == '.pth': inert_pth.append(target_name)
            del body
        sys.dont_write_bytecode = True; sys.path.insert(0, str(site))
        ledger['packaging_utility_import_attempts'] += 1
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name, parse_wheel_filename
        from packaging.specifiers import SpecifierSet
        from packaging.version import Version
        from packaging.tags import sys_tags
        ledger['packaging_utility_import_returned'] += 1
        import packaging
        need(Path(packaging.__file__).is_relative_to(site) and packaging.__version__ == '25.0', 'PINNED_PACKAGING_UTILITY')
        tags = set(sys_tags()); versions = {row['name']: row['version'] for row in lock['wheels']}
        versions.update({name: row['version'] for name, row in lock['reused'].items()})
        def req_key(text):
            r = Requirement(text)
            return (canonicalize_name(r.name), tuple(sorted(r.extras)), str(r.specifier), str(r.marker), r.url)
        verified_metadata = []; closure_checks = 0
        for wheel in lock['wheels']:
            name = wheel['name']; message = email.message_from_bytes(metadata[name])
            need(canonicalize_name(message['Name']) == name and message['Version'] == wheel['version']
                 and Version('3.14.4') in SpecifierSet(message.get('Requires-Python', '')), 'WHEEL_METADATA_VERSION')
            wheel_tags = parse_wheel_filename(wheel['filename'])[3]
            need(bool(wheel_tags & tags), 'ACTUAL_INTERPRETER_WHEEL_TAG')
            actual_requires = message.get_all('Requires-Dist', [])
            need(sorted(map(req_key, actual_requires)) == sorted(map(req_key, wheel['requires_dist'])),
                 'OFFICIAL_JSON_VERSUS_WHEEL_REQUIREMENTS')
            for text in actual_requires:
                req = Requirement(text)
                if req.marker is None or req.marker.evaluate(lock['target_environment']):
                    key = canonicalize_name(req.name)
                    need(not req.extras and req.url is None and key in versions
                         and Version(versions[key]) in req.specifier, 'INSTALLED_DEPENDENCY_CLOSURE')
                    closure_checks += 1
            verified_metadata.append({'name': name, 'version': message['Version'],
                                      'bytes': len(metadata[name]), 'sha256': sha(metadata[name])})
        for name, row in lock['reused'].items():
            path = Path(row['root']) / (name + '-' + row['version'] + '.dist-info') / 'METADATA'
            body = read_pin(path, {'bytes': row['metadata_bytes'], 'sha256': row['metadata_sha256']}, 128 << 10)
            message = email.message_from_bytes(body)
            need(canonicalize_name(message['Name']) == name and message['Version'] == row['version'], 'REUSED_METADATA')
            for text in message.get_all('Requires-Dist', []):
                req = Requirement(text)
                if req.marker is None or req.marker.evaluate(lock['target_environment']):
                    key = canonicalize_name(req.name)
                    need(key in versions and Version(versions[key]) in req.specifier, 'REUSED_DEPENDENCY_CLOSURE')
                    closure_checks += 1
            verified_metadata.append({'name': name, 'version': row['version'], 'bytes': len(body), 'sha256': sha(body)})
        need(ledger['wheel_reads_returned'] == 32 and ledger['members_written'] == ledger['members_declared']
             and ledger['expanded_bytes_written'] == ledger['expanded_bytes_declared'], 'COMPLETE_OVERLAY')
        for path in sorted(directories, key=lambda p: len(p.parts), reverse=True): fsync_dir(path)
        manifest_pin = save('OVERLAY_MANIFEST.json', {'files': manifest})
        save('VERIFIED_METADATA.json', {'distributions': verified_metadata, 'closure_checks': closure_checks,
                                      'inert_pth_files': inert_pth, 'pth_execution': False})
    except BaseException as exc:
        failure = {'class': type(exc).__name__, 'message': str(exc)[:512]}
    result = {'schema': 'hepta-pocket72-cpu-overlay-result-v1', 'event': EVENT, 'complete': failure is None,
              'failure': failure, 'source_sha256': sha(source), 'protocol_sha256': sha(raw), 'ledger': ledger,
              'manifest': manifest_pin if failure is None else None, 'partial_files_retained': failure is not None,
              'root': str(ROOT), 'site': str(ROOT / 'site'), 'native_ABI_not_tested': True,
              'CPU_before_result': time.process_time(), 'wall_before_result': time.monotonic() - started}
    pin = save('RESULT.json', result); fsync_dir(ROOT); fsync_dir(ROOT.parent)
    print(json.dumps({'event': EVENT, 'result': pin, 'complete': result['complete'], 'failure': failure,
                      'ledger': ledger, 'CPU_after_fsync': time.process_time(),
                      'wall_after_fsync': time.monotonic() - started}, sort_keys=True), flush=True)
    need(failure is None and time.process_time() < 30 and time.monotonic() - started < 45,
         'TERMINAL_SUCCESS_AND_POSTFLUSH_BUDGET')


if __name__ == '__main__': main()
