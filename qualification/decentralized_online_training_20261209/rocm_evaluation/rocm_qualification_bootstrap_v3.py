#!/usr/bin/env python3
"""Create-only guarded ROCm qualification and complete bounded evidence.

This wrapper changes transport, task-private temporary/cache paths and observation only. Scientific execution
requires --execute and a separately approved immutable package identity.
The h.process_start invocation must independently impose CPUQuota=100%,
MemoryMax<=6 GiB and the 600-second whole-job supervisor timeout.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
MAX_FILE = 32 << 20
ARCHIVE_RAW = 24 << 20
MAX_ARCHIVES = 16
MAX_ENTRIES = 10000
EXPECTED_SCHEMA = 'hepta-rocm-parent-native-qualification-v2'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    raw = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    with temporary.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read(path, limit=MAX_FILE):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, 'Canonical regular read')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, 'Bounded regular input')
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        require(stamp(before) == stamp(after) and len(raw) == before.st_size and len(raw) <= limit,
                'Complete stable read')
    return raw


def name_path(name):
    path = Path(name)
    require(isinstance(name, str) and name and not path.is_absolute() and '..' not in path.parts
            and str(path) == name and '\\' not in name and '\x00' not in name
            and len(name.encode()) <= 240, 'Canonical package/evidence member')
    return path


def extract(bundle, target, expected_bundle, expected_lock):
    raw = read(bundle)
    require(digest(raw) == expected_bundle, 'External complete qualification bundle hash')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and 1 <= len(names) <= 500, 'Unique bounded package inventory')
        require(sum(i.file_size for i in archive.infolist()) <= MAX_FILE, 'Uncompressed package cap')
        lock_raw = archive.read('EXECUTION_LOCK.json')
        require(digest(lock_raw) == expected_lock, 'External complete qualification lock hash')
        lock = json.loads(lock_raw)
        require(lock['schema'] == EXPECTED_SCHEMA, 'New ROCm qualification schema')
        require(set(names) == set(lock['files']) | {'EXECUTION_LOCK.json'}, 'Complete locked package set')
        target.mkdir(exist_ok=False)
        for info in archive.infolist():
            name = name_path(info.filename)
            require(stat.S_ISREG(info.external_attr >> 16) and not info.flag_bits & 1,
                    'Regular unencrypted package member')
            value = archive.read(info)
            if info.filename == 'EXECUTION_LOCK.json':
                require(value == lock_raw, 'Unchanged package lock')
                mode = 0o644
            else:
                rec = lock['files'][info.filename]
                require(len(value) == rec['bytes'] and digest(value) == rec['sha256'],
                        'Complete package member identity')
                mode = int(rec['mode'], 8)
                require(mode in (0o644, 0o755), 'Package member mode')
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as stream:
                stream.write(value)
            destination.chmod(mode)
    return lock, {'input_lock_sha256': expected_lock, 'bundle_sha256': expected_bundle,
                  'files': len(names), 'extraction_create_only': True}


def package_unchanged(package, lock, lock_sha):
    actual = set()
    for path in package.rglob('*'):
        require(not path.is_symlink(), 'Package symlink after execution')
        if path.is_dir():
            continue
        require(path.is_file(), 'Package nonregular entry after execution')
        actual.add(str(path.relative_to(package)))
    require(actual == set(lock['files']) | {'EXECUTION_LOCK.json'}, 'Final complete package inventory')
    require(digest(read(package / 'EXECUTION_LOCK.json')) == lock_sha, 'Final immutable lock')
    for name, rec in lock['files'].items():
        raw = read(package / name)
        require(len(raw) == rec['bytes'] and digest(raw) == rec['sha256'], 'Final immutable source/input bytes')
    return True


def resource_limits():
    """Check effective v2 cgroup limits inherited by this actual process."""
    rows = Path('/proc/self/cgroup').read_text().splitlines()
    matches = [r.split(':', 2)[2] for r in rows if r.startswith('0::')]
    require(len(matches) == 1, 'Actual unified cgroup identity required')
    root = Path('/sys/fs/cgroup')
    group = root / matches[0].lstrip('/')
    require(group.resolve().is_relative_to(root), 'Cgroup path namespace')
    observed, cpu, memory = [], [], []
    while group.is_relative_to(root):
        item = {'path': str(group)}
        if (group / 'cpu.max').is_file():
            value = (group / 'cpu.max').read_text().strip()
            item['cpu.max'] = value
            quota, period = value.split()
            if quota != 'max':
                cpu.append((int(quota), int(period)))
        if (group / 'memory.max').is_file():
            value = (group / 'memory.max').read_text().strip()
            item['memory.max'] = value
            if value != 'max':
                memory.append(int(value))
        observed.append(item)
        if group == root:
            break
        group = group.parent
    require(any(0 < q <= p for q, p in cpu), 'Actual cgroup CPU capacity must be at most one CPU')
    require(memory and 0 < min(memory) <= 6442450944, 'Actual cgroup memory must be at most 6 GiB')
    return {'hierarchy': observed, 'effective_memory_max_bytes': min(memory),
            'one_cpu_or_stricter_limit_present': True,
            'whole_job_timeout_seconds_imposed_by_h_supervisor': 600}


def inventory(science):
    if not science.exists():
        return []
    require(science.is_dir() and not science.is_symlink(), 'Science output directory')
    rows, total = [], 0
    for path in sorted(science.rglob('*')):
        require(not path.is_symlink(), 'Evidence symlink')
        if path.is_dir():
            continue
        require(path.is_file() and path.name != 'model.safetensors', 'Regular evidence without checkpoint copy')
        name_path(str(path.relative_to(science)))
        raw = read(path, ARCHIVE_RAW)
        total += len(raw)
        require(total <= MAX_ARCHIVES * ARCHIVE_RAW, 'Complete evidence total byte bound')
        rows.append({'path': str(path.relative_to(science)), 'bytes': len(raw),
                     'sha256': digest(raw), 'mode': oct(stat.S_IMODE(path.stat().st_mode))})
        require(len(rows) <= MAX_ENTRIES, 'Complete evidence entry bound')
    return rows


def archive_evidence(science, output):
    rows = inventory(science)
    groups, size = [[]], 0
    for row in rows:
        if groups[-1] and size + row['bytes'] > ARCHIVE_RAW:
            groups.append([])
            size = 0
        require(len(groups) <= MAX_ARCHIVES, 'Evidence archive count bound')
        groups[-1].append(row)
        size += row['bytes']
    archives = []
    for i, group in enumerate(groups):
        path = output / ('ROCM_QUALIFICATION_EVIDENCE_%02d.zip' % i)
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            for row in group:
                value = read(science / row['path'], ARCHIVE_RAW)
                require(len(value) == row['bytes'] and digest(value) == row['sha256'], 'Evidence changed while packing')
                info = zipfile.ZipInfo(row['path'])
                info.external_attr = (stat.S_IFREG | int(row['mode'], 8)) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=3)
        value = read(path)
        archives.append({'name': path.name, 'bytes': len(value), 'sha256': digest(value),
                         'files': len(group), 'raw_bytes': sum(r['bytes'] for r in group)})
    require(inventory(science) == rows, 'Evidence inventory changed during packing')
    manifest = {'schema': 'hepta-rocm-qualification-complete-evidence-v2',
                'complete_inventory': True, 'files': rows, 'archives': archives,
                'raw_bytes': sum(r['bytes'] for r in rows), 'checkpoint_written_or_archived': False}
    write(output / 'PORTABILITY_EVIDENCE_MANIFEST.json', manifest)
    return manifest


RUNTIME_CONTRACT_SCHEMA = 'hepta-rocm-private-runtime-paths-contract-v3'
BOOTSTRAP_SCHEMA = 'hepta-rocm-qualification-bootstrap-v3'
RUNTIME_ENVIRONMENT_PATHS = {'TMPDIR': 'tmp', 'TMP': 'tmp', 'TEMP': 'tmp', 'XDG_CACHE_HOME': 'cache', 'PYTORCH_KERNEL_CACHE_PATH': 'cache/torch-kernels', 'TORCH_EXTENSIONS_DIR': 'cache/torch-extensions', 'TORCHINDUCTOR_CACHE_DIR': 'cache/torchinductor', 'TRITON_CACHE_DIR': 'cache/triton', 'AMD_COMGR_CACHE_DIR': 'cache/comgr', 'MIOPEN_USER_DB_PATH': 'cache/miopen-db', 'MIOPEN_CUSTOM_CACHE_DIR': 'cache/miopen'}


def runtime_contract(path, expected_sha256, bundle_sha256, lock_sha256):
    raw = read(path)
    require(digest(raw) == expected_sha256, 'Exact private runtime contract identity')
    contract = json.loads(raw)
    wrapper_sha256 = digest(read(Path(__file__).absolute()))
    require(contract['schema'] == RUNTIME_CONTRACT_SCHEMA
            and contract['bootstrap_schema'] == BOOTSTRAP_SCHEMA
            and contract['wrapper_sha256'] == wrapper_sha256,
            'Exact reviewed wrapper revision')
    require(contract['scientific_schema'] == EXPECTED_SCHEMA
            and contract['scientific_bundle_sha256'] == bundle_sha256
            and contract['scientific_lock_sha256'] == lock_sha256,
            'Private paths revision preserves exact scientific package')
    require(contract['environment_relative_paths'] == RUNTIME_ENVIRONMENT_PATHS
            and contract['runtime_relative_directory'] == 'runtime-private-v3'
            and contract['directory_mode'] == '0o700'
            and contract['minimum_free_bytes'] == 1073741824
            and contract['minimum_free_inodes'] == 1024
            and contract['anonymous_probe_bytes'] == 1048576,
            'Fixed task-private runtime path and capacity policy')
    require(contract['environment_scope'] == 'current_process_and_descendants'
            and contract['arithmetic_options_changed'] is False
            and contract['global_cache_deletion_or_quota_change'] is False,
            'Execution-path-only revision')
    return contract, {'contract_sha256': expected_sha256, 'wrapper_sha256': wrapper_sha256,
                      'schema': RUNTIME_CONTRACT_SCHEMA}


def prepare_private_runtime(output, contract):
    require('torch' not in sys.modules, 'Private runtime paths precede Torch import')
    require(output.resolve(strict=True) == output
            and output.parent == Path(contract['output_parent']),
            'Canonical task-owned output parent')
    require(output.stat().st_uid == os.getuid(), 'Current account owns new output')
    runtime = output / contract['runtime_relative_directory']
    runtime.mkdir(mode=0o700, exist_ok=False)
    for name in sorted(set(RUNTIME_ENVIRONMENT_PATHS.values()), key=lambda v: (len(Path(v).parts), v)):
        directory = runtime / name
        directory.mkdir(mode=0o700, exist_ok=False)
        require(directory.resolve(strict=True) == directory
                and directory.stat().st_uid == os.getuid()
                and stat.S_IMODE(directory.stat().st_mode) == 0o700,
                'Fresh private runtime directory')
    capacity = os.statvfs(runtime)
    free_bytes = capacity.f_bavail * capacity.f_frsize
    require(free_bytes >= contract['minimum_free_bytes']
            and capacity.f_favail >= contract['minimum_free_inodes'],
            'Private runtime has declared free space and inodes')
    temporary = runtime / 'tmp'
    fd = os.open(temporary, os.O_TMPFILE | os.O_RDWR | os.O_CLOEXEC, 0o600)
    written = 0
    try:
        block = b'\0' * 65536
        while written < contract['anonymous_probe_bytes']:
            count = os.write(fd, block[:min(len(block), contract['anonymous_probe_bytes'] - written)])
            require(count > 0, 'Complete anonymous capacity probe')
            written += count
        os.fsync(fd)
    finally:
        os.close(fd)
    previous = {name: os.environ.get(name) for name in RUNTIME_ENVIRONMENT_PATHS}
    overrides = {name: str(runtime / value) for name, value in RUNTIME_ENVIRONMENT_PATHS.items()}
    os.environ.update(overrides)
    return {'runtime_root': str(runtime), 'prior_environment': previous,
            'environment_overrides': overrides, 'created_before_torch_import': True,
            'all_directories_create_only': True, 'directory_mode': '0o700',
            'free_bytes_before_probe': free_bytes, 'free_inodes_before_probe': capacity.f_favail,
            'anonymous_probe_bytes_written_and_fsynced': written,
            'anonymous_probe_closed': True, 'shared_cache_or_quota_modified': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--expected-bundle-sha256', required=True)
    parser.add_argument('--expected-lock-sha256', required=True)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--runtime-contract', required=True, type=Path)
    parser.add_argument('--expected-runtime-contract-sha256', required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    output = args.out.absolute()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    package, science = output / 'inputs', output / 'science'
    record = {'schema': BOOTSTRAP_SCHEMA, 'execute_requested': args.execute,
              'execution_complete': False, 'eligible_profile_for_prospective_four_arm_run': False,
              'source_guard_before_import': False,
              'science_exit_code': None, 'fresh_model_output_calls': 0,
              'failure': None, 'cleanup_failures': [], 'original_cuda_qualification_claimed': False}
    lock = None
    code = 2
    try:
        lock, record['package_extraction'] = extract(args.bundle.absolute(), package,
            args.expected_bundle_sha256, args.expected_lock_sha256)
        record['source_guard_before_import'] = True
        runtime, record['runtime_contract'] = runtime_contract(args.runtime_contract.absolute(),
            args.expected_runtime_contract_sha256, args.expected_bundle_sha256, args.expected_lock_sha256)
        if args.execute:
            record['resource_limits'] = resource_limits()
            record['private_runtime_paths'] = prepare_private_runtime(output, runtime)
            contract = json.loads(read(package / 'data/ROCM_ENVIRONMENT.json'))
            require(output.parent == Path(contract['remote_root']), 'New task-owned qualification output origin')
            deps = Path(contract['remote_root']) / contract['tokenizer_transport']['task_relative_destination']
            sys.path.insert(0, str(deps))
            sys.path.insert(0, str(package / 'source'))
            import rocm_asset_transport
            require(Path(rocm_asset_transport.__file__).resolve() == package / 'source/rocm_asset_transport.py',
                    'Frozen transport module origin')
            rocm_asset_transport.verify_tokenizer_copy(package)
            import portability_runner
            require(Path(portability_runner.__file__).resolve() == package / 'source/portability_runner.py',
                    'Frozen scientific runner origin')
            write(output / 'BOOTSTRAP_RESULT.json', record)
            code = portability_runner.main(package, science, args.expected_lock_sha256)
            record['science_exit_code'] = code
            report_raw = read(science / 'PORTABILITY_RESULT.json')
            report = json.loads(report_raw)
            with (output / 'PORTABILITY_RESULT.json').open('xb') as stream:
                stream.write(report_raw)
            record['execution_complete'] = bool(code == 0 and report['execution_complete'] and report['integrity_passed'])
            record['eligible_profile_for_prospective_four_arm_run'] = report.get('eligible_profile_for_prospective_four_arm_run', False)
            record['source_report_sha256'] = digest(report_raw)
            rocm_asset_transport.verify_tokenizer_copy(package)
            record['tokenizer_copy_unchanged'] = True
        else:
            record['zero_model_call_package_preflight_complete'] = True
            code = 0
    except Exception as exc:
        record['execution_complete'] = False
        record['eligible_profile_for_prospective_four_arm_run'] = False
        record['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        code = 2
    finally:
        if lock is not None:
            try:
                record['frozen_inputs_unchanged'] = package_unchanged(package, lock, args.expected_lock_sha256)
            except Exception as exc:
                record['cleanup_failures'].append({'step': 'package_integrity', 'type': type(exc).__name__, 'message': str(exc)})
                record['execution_complete'] = False
                record['eligible_profile_for_prospective_four_arm_run'] = False
                code = 2
        try:
            archive_start = time.monotonic()
            archive_evidence(science, output)
            record['evidence_archive_seconds'] = time.monotonic() - archive_start
            record['evidence_manifest_sha256'] = digest(read(output / 'PORTABILITY_EVIDENCE_MANIFEST.json'))
        except Exception as exc:
            record['cleanup_failures'].append({'step': 'complete_evidence_archive', 'type': type(exc).__name__, 'message': str(exc)})
            record['execution_complete'] = False
            record['eligible_profile_for_prospective_four_arm_run'] = False
            code = 2
        record['whole_bootstrap_seconds'] = time.monotonic() - started
        record['whole_job_timeout_seconds_imposed_by_h_supervisor'] = 600
        write(output / 'BOOTSTRAP_RESULT.json', record)
        print(json.dumps(record, ensure_ascii=False, allow_nan=False), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
