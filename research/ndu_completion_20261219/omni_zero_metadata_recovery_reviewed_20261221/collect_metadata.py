"""SOURCE ONLY candidate: recover failed-Q dependency bytes; do not import them."""
import sys
ORIGINAL_BYTECODE = sys.dont_write_bytecode
sys.dont_write_bytecode = True
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import tarfile
import time
import traceback

ORIGINAL_JOB = '171912b2-ec85-488f-a795-18be72d456a7'
OLD = Path('/content/hepta_jobs') / ORIGINAL_JOB / 'work/ndu_zero_weight_v1'
DIST = Path('/usr/local/lib/python3.13/dist-packages')
OUTPUT = Path.cwd() / 'ndu_zero_metadata_v1'
ANCHORS = {
    'source/SOURCE_FREEZE.json': (1732, 'd57ccfe905f81260de4244beea469628a9f49071e292aace0af7576ae76e0736'),
    'source/qualify_zero.py': (11827, '70eb8cbf6a275184aec7a470e5ad37dec2b40084303910dc07b30377a2312cf1'),
    'work/evidence/qualification/RESULT.json': (19507, 'e191fb9bbe095da091411136a7b558de7830ce939e31f084e41cbe6cb199822f'),
}
FIXED = {
    'python/ctypes_util.py': Path('/usr/lib/python3.13/ctypes/util.py'),
    'python/subprocess.py': Path('/usr/lib/python3.13/subprocess.py'),
    'torch/__init__.py': DIST / 'torch/__init__.py',
    'torch/cuda/__init__.py': DIST / 'torch/cuda/__init__.py',
    'torch/cuda/_utils.py': DIST / 'torch/cuda/_utils.py',
}
REQUIRED_PATHFINDER = ['__init__.py', '_dynamic_libs/load_nvidia_dynamic_lib.py',
                       '_dynamic_libs/platform_loader.py', '_dynamic_libs/load_dl_linux.py']
VIOLATIONS = []


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def identity(path, cap):
    path = Path(path)
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'bounded_regular_file:' + str(path))
    digest, count = hashlib.sha256(), 0
    with path.open('rb') as handle:
        while chunk := handle.read(65536):
            count += len(chunk)
            require(count <= cap, 'read_byte_cap')
            digest.update(chunk)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'file_changed_during_read')
    require(count == before.st_size, 'file_size_changed')
    return {'bytes': count, 'sha256': digest.hexdigest()}


def save(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())


def guard(event, args):
    forbidden = event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.posix_spawnp',
                          'os.exec', 'socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                          'ctypes.dlopen', 'resource.setrlimit')
    forbidden |= event == 'import' and str(args[0]).split('.')[0] in ('torch', 'cuda', 'funasr', 'transformers')
    if forbidden:
        VIOLATIONS.append(event)
        raise RuntimeError('metadata_only_forbids:' + event)


def anchors():
    observed = {name: identity(OLD / name, 262144) for name in ANCHORS}
    for name, (size, digest) in ANCHORS.items():
        require(observed[name] == {'bytes': size, 'sha256': digest}, 'original_failed_Q_anchor:' + name)
    return observed


def collect(result):
    require(sys.version_info[:3] == (3, 13, 18), 'same_python_version')
    require(identity(Path(sys.executable).resolve(), 16 << 20) ==
            {'bytes': 6536120, 'sha256': 'dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f'},
            'same_python_binary')
    require(resource.getrlimit(resource.RLIMIT_FSIZE) == (134217728, 134217728), 'unchanged_128MiB_fsize')
    result['anchors_before'] = anchors()
    sources = dict(FIXED)
    base = DIST / 'cuda/pathfinder'
    for count, path in enumerate(sorted(base.rglob('*.py')), 1):
        require(count <= 64 and path.resolve().is_relative_to(base.resolve()), 'pathfinder_source_scope')
        sources['pathfinder/' + str(path.relative_to(base))] = path
    require(all('pathfinder/' + n in sources for n in REQUIRED_PATHFINDER), 'traceback_sources_present')
    for pattern in ['torch-*.dist-info', 'cuda_pathfinder-*.dist-info', 'cuda_bindings-*.dist-info']:
        choices = list(DIST.glob(pattern))
        require(len(choices) == 1, 'one_public_package_metadata:' + pattern)
        sources['package_metadata/' + choices[0].name + '/METADATA'] = choices[0] / 'METADATA'
    result['source_before'], total = {}, 0
    for name, path in sorted(sources.items()):
        ident = identity(path, 262144)
        total += ident['bytes']
        require(total <= 2 << 20, 'total_source_bytes_cap')
        with path.open('rb') as handle:
            data = handle.read(262145)
        require(len(data) <= 262144, 'source_copy_byte_cap')
        require({'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} == ident, 'source_copy_identity')
        destination = OUTPUT / 'source_bytes' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as handle:
            handle.write(data)
        result['source_before'][name] = {'origin': str(path), **ident}
    command = Path('/sbin/ldconfig')
    resolved = command.resolve(strict=True)
    require(resolved.is_file(), 'ldconfig_regular_resolved_binary')
    result['ldconfig'] = {'requested_path': str(command), 'resolved_path': str(resolved),
                          'requested_is_symlink': command.is_symlink(), 'mode': stat.S_IMODE(resolved.stat().st_mode),
                          'uid': resolved.stat().st_uid, 'gid': resolved.stat().st_gid,
                          'identity_before': identity(resolved, 16 << 20), 'executions': 0}
    with resolved.open('rb') as handle:
        result['ldconfig']['first_64_bytes_hex'] = handle.read(64).hex()
    cache = Path('/etc/ld.so.cache')
    result['ld_so_cache'] = {'path': str(cache), 'identity_before': identity(cache, 2 << 20)}
    result['source_after'] = {name: {'origin': str(path), **identity(path, 262144)}
                              for name, path in sorted(sources.items())}
    result['anchors_after'] = anchors()
    require(command.resolve(strict=True) == resolved, 'ldconfig_resolution_unchanged')
    result['ldconfig']['identity_after'] = identity(resolved, 16 << 20)
    result['ld_so_cache']['identity_after'] = identity(cache, 2 << 20)
    require(result['source_before'] == result['source_after'], 'source_bytes_unchanged')
    require(result['anchors_before'] == result['anchors_after'], 'old_failure_unchanged')
    require(result['ldconfig']['identity_before'] == result['ldconfig']['identity_after'], 'ldconfig_unchanged')
    require(result['ld_so_cache']['identity_before'] == result['ld_so_cache']['identity_after'], 'cache_unchanged')
    require(not VIOLATIONS, 'scope_violation_latched')
    result.update(source_count=len(sources), total_source_bytes=total, collected=True)


def main():
    started = time.monotonic()
    result = {'schema': 'hepta.omni.zero.metadata-recovery.v1', 'collected': False,
              'original_provider_job': ORIGINAL_JOB, 'torch_imports': 0, 'subprocess_launches': 0,
              'model_or_Q_executions': 0, 'weight_bytes_read': 0, 'network_requests': 0,
              'limits_modified': False, 'bytecode_original': ORIGINAL_BYTECODE,
              'scope_violations': VIOLATIONS, 'output_bound_claim': 'Source/metadata only; no ldconfig output observed.'}
    OUTPUT.mkdir(exist_ok=False)
    sys.addaudithook(guard)
    try:
        collect(result)
    except Exception:
        result['error'] = traceback.format_exc()
    result['elapsed_main_seconds'] = time.monotonic() - started
    result['collected'] = result['collected'] and not VIOLATIONS
    save(OUTPUT / 'RESULT.json', result)
    files = {str(p.relative_to(OUTPUT)): identity(p, 2 << 20) for p in sorted(OUTPUT.rglob('*')) if p.is_file()}
    save(OUTPUT / 'MANIFEST.json', {'files': files})
    result['passed'] = False
    try:
        archive = Path.cwd() / 'ndu_zero_metadata.tar.xz'
        with archive.open('xb') as handle, tarfile.open(fileobj=handle, mode='w:xz') as bundle:
            for path in sorted(OUTPUT.rglob('*')):
                if path.is_file():
                    bundle.add(path, arcname='evidence/' + str(path.relative_to(OUTPUT)), recursive=False)
        result['archive'] = identity(archive, 8 << 20)
        result['passed'] = result['collected'] and not VIOLATIONS
    except Exception:
        result['archive_error'] = traceback.format_exc()
    sys.dont_write_bytecode = ORIGINAL_BYTECODE
    result['bytecode_restored'] = sys.dont_write_bytecode
    save(Path.cwd() / 'ndu_zero_metadata.json', result)
    print(json.dumps({'metadata_passed': result['passed'], 'original_Q_still_failed': True,
                      'torch_imports': 0, 'ldconfig_executions': 0}))
    return 0 if result['passed'] else 1


try:
    raise SystemExit(main())
finally:
    sys.dont_write_bytecode = ORIGINAL_BYTECODE
