"""Source-only read-only host probe. Root selects one mode; no scientific entry."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import platform
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import zipfile

PROFILE = 'ndu.mm4.hard-lower.readonly-preflight.v2'
PAIRED_SHA = 'aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
MAX_FILE = 16 << 20
MAX_READ = 128 << 20
OUTPUT_CAP = 8 << 20


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + '\n').encode()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def state(st):
    return {'dev': st.st_dev, 'ino': st.st_ino, 'mode': st.st_mode,
            'nlink': st.st_nlink, 'bytes': st.st_size,
            'mtime_ns': st.st_mtime_ns, 'ctime_ns': st.st_ctime_ns}


def desc(value):
    if (type(value.get('bytes')) is not int or not 0 <= value['bytes'] <= MAX_FILE
            or type(value.get('sha256')) is not str or len(value['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in value['sha256'])):
        raise ValueError('Exact bounded bytes/SHA descriptor')
    return {k: value[k] for k in ('bytes', 'sha256')}


class Reports:
    def __init__(self, root):
        self.root = root; self.files = {}; self.total = 0; self.sequence = 0
        root.mkdir(exist_ok=False)
        sync_directory(root); sync_directory(root.parent)
        (root / 'events').mkdir(exist_ok=False)
        sync_directory(root / 'events'); sync_directory(root)

    def raw(self, name, raw):
        if self.total + len(raw) > OUTPUT_CAP:
            raise ValueError('8MiB report hard cap')
        path = self.root / name
        with path.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        sync_directory(path.parent)
        if path.read_bytes() != raw:
            raise OSError('Complete report readback')
        self.files[name] = pin(raw); self.total += len(raw)
        return pin(raw)

    def save(self, name, value):
        return self.raw(name, encoded(value))

    def event(self, kind, value):
        name = 'events/' + str(self.sequence).zfill(6) + '_' + kind + '.json'
        self.sequence += 1
        return self.save(name, value)


def read_original(path, wanted, *, keep=False, counter=None):
    wanted = desc(wanted); before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('Original nonsymlink regular single-link file required')
    if before.st_size != wanted['bytes']:
        raise ValueError('Length mismatch before body read')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    h = hashlib.sha256(); n = 0; parts = [] if keep else None
    try:
        if state(os.fstat(fd)) != state(before):
            raise ValueError('Path changed before open')
        if counter is not None:
            counter['file_opens'] += 1
        while True:
            block = os.read(fd, min(1 << 20, wanted['bytes'] - n + 1))
            if not block:
                break
            n += len(block)
            if counter is not None:
                counter['bytes_read'] += len(block)
            if n > wanted['bytes']:
                raise ValueError('File grew beyond fixed bytes')
            h.update(block)
            if parts is not None:
                parts.append(block)
        end = os.fstat(fd)
    finally:
        os.close(fd)
    if state(before) != state(end) or state(before) != state(path.lstat()):
        raise ValueError('File identity changed during full read')
    got = {'bytes': n, 'sha256': h.hexdigest()}
    if got != wanted:
        raise ValueError('Full EOF/SHA differs from original')
    return {'path': str(path), **got, 'before': state(before), 'after': state(end),
            'full_EOF': True, 'body_not_decoded': True}, (b''.join(parts) if keep else None)


def admit_source(root, source_sha, reports):
    path = root / 'SOURCE_MANIFEST.json'; size = path.lstat().st_size
    if size > 1 << 20:
        raise ValueError('Bounded preflight manifest')
    record, raw = read_original(path, {'bytes': size, 'sha256': source_sha}, keep=True)
    reports.event('source_manifest_return', record)
    mf = json.loads(raw)
    if (mf.get('schema') != 'ndu.mm4.hard-lower.readonly-preflight.source.v2'
            or mf.get('paired_source_manifest_sha256') != PAIRED_SHA
            or mf.get('state') != 'SOURCE_ONLY_NOT_EXECUTED'
            or not 1 <= len(mf['files']) <= 256):
        raise ValueError('Exact source-only profile')
    total = 0; saved = {}
    retained = ('metadata/ROG_DEPENDENCY_PLAN.json', 'evidence/paired/SOURCE_MANIFEST.json')
    for name, wanted in mf['files'].items():
        p = PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or len(name.encode()) > 240:
            raise ValueError('Confined source names')
        total += desc(wanted)['bytes']
        if total > 8 << 20:
            raise ValueError('Preflight source8MiB cap')
        record, data = read_original(root / name, wanted, keep=name in retained)
        reports.event('source_return', record)
        if data is not None:
            saved[name] = data
    plan = json.loads(saved[retained[0]]); paired = json.loads(saved[retained[1]])
    if (plan['paired_source_manifest_sha256'] != PAIRED_SHA
            or pin(saved[retained[1]]) != plan['paired_source_manifest']
            or len(plan['required_original_files']) != 27
            or len({x['path'] for x in plan['required_original_files']}) != 27
            or len(paired['files']) != 186):
        raise ValueError('Unchanged paired187/source and original27 dependencies')
    return plan, paired


def check_archive(raw, paired, mf_pin, reports):
    wanted = dict(paired['files']); wanted['SOURCE_MANIFEST.json'] = mf_pin
    members = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != 187 or len(set(names)) != 187 or set(names) != set(wanted):
            raise ValueError('Exact187 archive members')
        if sum(i.file_size for i in z.infolist()) > 8 << 20:
            raise ValueError('Original8MiB source cap')
        for name in names:
            p = PurePosixPath(name)
            if name.endswith('/') or p.is_absolute() or '..' in p.parts or '\\' in name or len(name.encode()) > 240:
                raise ValueError('Original archive name gate')
            reports.event('member_request', {'name': name, 'expected': wanted[name]})
            data = z.read(name); record = {'name': name, **pin(data), 'EOF_CRC': True}
            reports.event('member_return', record)
            if pin(data) != wanted[name]:
                raise ValueError('Whole member SHA: ' + name)
            members.append(record)
    return {'full_members': members, 'extracted': False, 'candidate_imported': False}


def main(a):
    started = time.monotonic(); root = Path(a.package_root); output = Path(a.output)
    if not root.is_absolute() or output != root / ('actual_' + a.mode.replace('-', '_') + '_v1'):
        raise ValueError('Fixed new output under absolute preflight root')
    inherited = {key: list(resource.getrlimit(getattr(resource, key)))
                 for key in ('RLIMIT_CPU', 'RLIMIT_AS', 'RLIMIT_FSIZE')}
    reports = Reports(output)
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    def alarm(_s, _f):
        raise TimeoutError('Fixed preflight wall budget')
    signal.signal(signal.SIGALRM, alarm); signal.alarm(50)
    reports.save('REQUEST.original.json', {**vars(a), 'inherited_limits': inherited})
    errors = []; files = []; counts = {}; details = {}
    def failure(label, exc):
        row = {'stage': label, 'type': type(exc).__name__, 'message': str(exc),
               'traceback': traceback.format_exc()}
        errors.append(row); reports.event('failed', row)
    def one(item, keep=False):
        role = item['role']; c = counts.setdefault(role, {'attempts': 0, 'file_opens': 0,
                                                         'bytes_read': 0, 'returns': 0})
        c['attempts'] += 1; reports.event('file_request', item)
        try:
            if sum(x['bytes_read'] for x in counts.values()) + item['bytes'] > MAX_READ:
                raise ValueError('128MiB total streamed input cap')
            record, raw = read_original(Path(item['path']), item, keep=keep, counter=c)
            record.update(label=item['label'], role=role, passed=True)
            c['returns'] += 1; files.append(record); reports.event('file_return', record)
            return raw
        except BaseException as exc:
            files.append({'label': item['label'], 'path': item['path'], 'role': role, 'passed': False})
            failure(item['label'], exc)
            if isinstance(exc, (TimeoutError, MemoryError, SystemExit, KeyboardInterrupt)):
                raise
            return None
    try:
        plan, paired = admit_source(root, a.source_sha, reports)
        env = plan['environment_runtime_metadata']
        observed = {'version': sys.version.split()[0], 'implementation': platform.python_implementation(),
                    'system': platform.system(), 'machine': platform.machine(), 'byteorder': sys.byteorder,
                    'executable': sys.executable, 'resolved_executable': str(Path(sys.executable).resolve())}
        details['environment'] = observed; reports.event('environment_return', observed)
        py = next(x['path'] for x in plan['required_original_files'] if x['label'] == 'python_executable')
        if (any(observed[k] != env[k] for k in ('version', 'implementation', 'system', 'machine', 'byteorder'))
                or Path(sys.executable).resolve() != Path(py).resolve()):
            raise ValueError('Original ROG Python only; no backend substitution')
        for item in plan['required_original_files']:
            one(item)
        loc = plan['locations']; exists = {}
        for key in ('source_package', 'installation_report', 'science_output', 'root_review', 'root_run_binding'):
            p = Path(loc[key]); exists[key] = {'path': str(p), 'exists_or_symlink': p.exists() or p.is_symlink()}
        details['existence_only'] = exists; reports.event('path_return', exists)
        if exists['science_output']['exists_or_symlink']:
            raise ValueError('Once-only science output already exists; do not replay')
        ancestor = Path(loc['paired_root'])
        while not ancestor.exists():
            if ancestor.parent == ancestor:
                raise ValueError('Existing filesystem ancestor required')
            ancestor = ancestor.parent
        if not ancestor.is_dir():
            raise ValueError('Destination ancestor must be a directory')
        usage = shutil.disk_usage(ancestor)
        disk = {'path': str(ancestor), 'total': usage.total, 'used': usage.used, 'free': usage.free,
                'required_free': plan['paired_resources']['outer']['required_free_disk_bytes'],
                'writable_searchable_metadata': os.access(ancestor, os.W_OK | os.X_OK),
                'write_probe': False, 'must_recheck_at_actual_entry': True}
        details['disk'] = disk; reports.event('disk_return', disk)
        if usage.free < disk['required_free'] or not disk['writable_searchable_metadata']:
            raise ValueError('Original12GiB disk gate not met')
        if a.mode != 'external':
            for item in plan['incoming']:
                raw = one(item, keep=item['role'] == 'source_archive')
                if raw is not None:
                    details['source_archive'] = check_archive(raw, paired, plan['paired_source_manifest'], reports)
            if a.mode == 'before-install':
                if any(exists[k]['exists_or_symlink'] for k in ('source_package', 'installation_report')):
                    raise ValueError('Create-only install destination/report already exists')
            else:
                installed = Path(loc['source_package']); wanted = dict(paired['files'])
                wanted['SOURCE_MANIFEST.json'] = plan['paired_source_manifest']; observed_names = []
                for directory, subdirs, names in os.walk(installed, followlinks=False):
                    if any((Path(directory) / d).is_symlink() for d in subdirs):
                        raise ValueError('Installed source directory symlink')
                    for name in names:
                        observed_names.append((Path(directory) / name).relative_to(installed).as_posix())
                        if len(observed_names) > 512:
                            raise ValueError('Source inventory cap')
                if len(observed_names) != 187 or set(observed_names) != set(wanted):
                    raise ValueError('Exact installed187; no extra files')
                for name, expected in wanted.items():
                    one({'label': 'installed/' + name, 'role': 'installed_source_hash_only',
                         'path': str(installed / name), **expected})
                p = Path(loc['installation_report']) / 'RESULT.json'; st = p.lstat()
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 1 << 20:
                    raise ValueError('Bounded original installer control')
                raw = p.read_bytes()
                if state(st) != state(p.lstat()):
                    raise ValueError('Stable full installer control')
                reports.raw('SOURCE_INSTALL_RESULT.original.json', raw)
                value = json.loads(raw); details['source_install_result'] = {'path': str(p), **pin(raw)}
                if (value.get('schema') != 'ndu.mm4.hard-lower.source-installation.v1'
                        or value.get('passed') is not True or value.get('error') is not None
                        or value.get('source_manifest_sha256') != PAIRED_SHA
                        or value.get('archive') != desc(plan['incoming'][0])
                        or len(value.get('installed', [])) != 187 or len(value.get('syntax', [])) != 93
                        or value.get('candidate_import_model_codec_target_native_gradient_calls') != 0
                        or value.get('source_only_not_scientific_admission') is not True):
                    raise ValueError('Actual source-only installation control')
                if {x['name']: desc(x) for x in value['installed']} != wanted:
                    raise ValueError('Installation control complete identity map')
    except BaseException as exc:
        failure('preflight', exc)
    finally:
        signal.alarm(10)
    result = {'schema': PROFILE + '.result', 'mode': a.mode, 'passed': not errors,
        'source_manifest_sha256': a.source_sha, 'paired_source_manifest_sha256': PAIRED_SHA,
        'original_file_results': files, 'operator_IO_by_role': counts, 'details': details,
        'errors': errors, 'primary_error': errors[0] if errors else None,
        'elapsed_seconds': time.monotonic() - started,
        'process_usage': list(resource.getrusage(resource.RUSAGE_SELF)),
        'candidate_imports': 0, 'model_codec_native_gradient_calls': 0,
        'numpy_imported': False, 'numpy_version_dynamic_check': 'DEFERRED_TO_FROZEN_RUNTIME',
        'new_private_source_reads': 0, 'prospective_target_reads': 0,
        'cloud_CLI_H_or_science_START_calls': 0, 'existing_input_source_writes': 0,
        'old_exposed_export_full_hash_reads_are_operator_IO': True,
        'scientific_admission': False, 'original_V1_peer_status': 'HOLD',
        'paired_V2_status': 'SOURCE_ONLY_REQUIRES_ROOT_ADMISSION',
        'root_authorization_and_revised_scientific_profile_still_required': True}
    reports.save('RESULT.json', result)
    reports.save('INDEX.json', {'files': dict(reports.files), 'bytes': reports.total,
        'own_full_byte_readback_and_file_parent_directory_fsync': True,
        'index_excludes_itself': True})
    signal.alarm(0)
    print(json.dumps({'passed': not errors, 'mode': a.mode, 'output': str(output),
                      'errors': len(errors), 'scientific_admission': False}, sort_keys=True), flush=True)
    return 0 if not errors else 1


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--package-root', required=True); p.add_argument('--source-sha', required=True)
    p.add_argument('--mode', choices=('external', 'before-install', 'installed'), required=True)
    p.add_argument('--output', required=True)
    raise SystemExit(main(p.parse_args()))
