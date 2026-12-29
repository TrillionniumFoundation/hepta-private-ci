"""Create-only real-type Rust compilation. Offline, isolated, no model calls."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import traceback
import zipfile


ROOT = Path('/home/qian-qi/work/ndu-bounded-numeric-worker-interface-29c21622-20261226-v1')
TOOLBIN = Path('/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin')
CACHE = Path('/home/qian-qi/.cargo/registry/cache/index.crates.io-1949cf8c6b5b557f')
TOOLS = {
    'rustc': (646032, 'ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75'),
    'cargo': (42865872, 'f30f9fd1b1d0b8fd10dc33219eb4cd4bec3543f40e434ac71f5a03fd0359063f'),
}
CRATES = (
    ('block-buffer', '0.10.4'), ('cfg-if', '1.0.4'),
    ('cpufeatures', '0.2.17'), ('crypto-common', '0.1.7'),
    ('digest', '0.10.7'), ('generic-array', '0.14.7'),
    ('libc', '0.2.186'), ('sha2', '0.10.9'),
    ('typenum', '1.20.0'), ('version_check', '0.9.5'),
)


def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def safe_path(root, name):
    if type(name) is not str or name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/')):
        raise ValueError('Canonical relative path required')
    path = root / name
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Symlink not admitted')
    return path


def identity(path, cap=256 * 1024**2):
    path = Path(path)
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Nonsymlink file required: ' + str(path))
    h = hashlib.sha256()
    with path.open('rb') as f:
        a = os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size > cap:
            raise ValueError('Bounded regular file required')
        n = 0
        while chunk := f.read(1024 * 1024):
            h.update(chunk); n += len(chunk)
        b = os.fstat(f.fileno())
    token = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if token(a) != token(b) or n != a.st_size:
        raise ValueError('File changed while read')
    return {'bytes': n, 'sha256': h.hexdigest(), 'nlink': b.st_nlink}


def put(path, raw, *, durable=True):
    path = Path(path)
    if type(raw) is not bytes or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Create-only bytes at a nonsymlink path')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        if durable:
            f.flush(); os.fsync(f.fileno())
    got = identity(path, max(1, len(raw)))
    if got['bytes'] != len(raw) or got['sha256'] != sha(raw):
        raise OSError('Output readback differs')
    return {'path': str(path), **got}


def save(root, name, v):
    return put(safe_path(root, name), canonical(v))


def source_rows(source, manifest):
    rows = []
    for expected in manifest['members']:
        row = identity(safe_path(source, expected['path']))
        if (row['bytes'], row['sha256']) != (expected['bytes'], expected['sha256']):
            raise ValueError('Source identity mismatch: ' + expected['path'])
        rows.append({'path': expected['path'], **row})
    return rows


def materialize(archive, archive_sha):
    ident = identity(archive, 1024 * 1024)
    if ident['sha256'] != archive_sha:
        raise ValueError('Source archive identity')
    raw = archive.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or len(names) > 256:
            raise ValueError('Source archive cardinality')
        manifest = json.loads(z.read('SOURCE_MANIFEST.json'))
        if set(names) != {'SOURCE_MANIFEST.json'} | {r['path'] for r in manifest['members']}:
            raise ValueError('Exact complete source members')
        source = ROOT / 'source'
        source.mkdir(exist_ok=False)
        for name in names:
            data = z.read(name)
            if len(data) > 1024 * 1024:
                raise ValueError('Bounded source member')
            put(safe_path(source, name), data, durable=False)
    own = identity(source / 'compile/run_worker_contracts.py')
    if own['sha256'] != identity(Path(__file__))['sha256']:
        raise ValueError('Executed runner is not the frozen runner')
    rows = source_rows(source, manifest)
    return source, manifest, rows, ident


def vendor(run, main_lock):
    by = {(p['name'], p['version']): p for p in main_lock['package']}
    rows = []
    vendor_root = run / 'vendor'
    vendor_root.mkdir(exist_ok=False)
    total = 0
    for name, version in CRATES:
        expected = by[(name, version)]
        if expected.get('source') != 'registry+https://github.com/rust-lang/crates.io-index':
            raise ValueError('Pinned registry package required')
        cached = CACHE / f'{name}-{version}.crate'
        info = identity(cached, 16 * 1024**2)
        if info['sha256'] != expected['checksum']:
            raise ValueError('Cache differs from fixed main checksum: ' + name)
        raw = cached.read_bytes()
        if sha(raw) != info['sha256']:
            raise ValueError('Cache changed between reads')
        # Existing Cargo cache is only read; the owned copy is retained.
        copy = put(run / 'registry_archives' / cached.name, raw)
        prefix = f'{name}-{version}'
        destination = vendor_root / prefix
        destination.mkdir(exist_ok=False)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tf:
            members = tf.getmembers()
            if len(members) > 8192:
                raise ValueError('Bounded registry tar member count')
            for m in members:
                if m.name.rstrip('/') == prefix and m.isdir():
                    continue
                if not m.name.startswith(prefix + '/'):
                    raise ValueError('Registry tar root')
                rel = m.name[len(prefix) + 1:]
                path = safe_path(destination, rel)
                if m.isdir():
                    path.mkdir(parents=True, exist_ok=True)
                    continue
                if not m.isfile() or m.size > 8 * 1024**2 or rel in files:
                    raise ValueError('Regular unique bounded registry member required')
                stream = tf.extractfile(m)
                if stream is None:
                    raise ValueError('Registry extraction stream')
                data = stream.read(m.size + 1)
                if len(data) != m.size:
                    raise ValueError('Exact registry member size')
                total += len(data)
                if total > 32 * 1024**2:
                    raise ValueError('Bounded vendor expansion')
                put(path, data, durable=False)
                files[rel] = sha(data)
        put(destination / '.cargo-checksum.json', canonical({
            'files': files, 'package': expected['checksum'],
        }), durable=False)
        rows.append({'name': name, 'version': version, 'original_cache': str(cached),
                     'archive': copy, 'expected_main_checksum': expected['checksum'],
                     'file_sha256': files, 'files': len(files)})
    return rows


def command(run, tag, argv, env, timeout):
    # Child streams go directly to owned files. They are synced and described
    # before any exit-status or parsed-output assertion.
    save(run, tag + '.REQUEST.json', {'argv': argv, 'cwd': '/', 'env': env,
                                     'timeout_seconds': timeout})
    stdout_path = run / (tag + '.stdout.original')
    stderr_path = run / (tag + '.stderr.original')
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic(); error = None; code = None
    with stdout_path.open('xb') as out, stderr_path.open('xb') as err:
        try:
            child = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                   cwd='/', env=env, timeout=timeout, check=False)
            code = child.returncode
        except BaseException as exc:
            error = {'type': type(exc).__name__, 'message': str(exc)}
        finally:
            out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {'argv': argv, 'exit_code': code, 'error': error,
              'wall_seconds': time.monotonic() - start,
              'user_seconds': after.ru_utime - before.ru_utime,
              'system_seconds': after.ru_stime - before.ru_stime,
              'max_rss_kib_process_children_so_far': after.ru_maxrss,
              'stdout': identity(stdout_path, 16 * 1024**2),
              'stderr': identity(stderr_path, 16 * 1024**2)}
    save(run, tag + '.PROCESS.json', report)
    if code != 0 or error is not None:
        raise RuntimeError('Retained command failed: ' + tag)
    return report


def build(source, run):
    original_lock = (source / 'pinned_main/codex-rs/Cargo.lock').read_bytes()
    main_lock = tomllib.loads(original_lock.decode())
    tools = {}
    for name, expected in TOOLS.items():
        got = identity(TOOLBIN / name)
        tools[name] = {'path': str(TOOLBIN / name), **got}
        if (got['bytes'], got['sha256']) != expected:
            raise ValueError('Tool identity changed: ' + name)
    save(run, 'TOOL_IDENTITIES.json', tools)
    python = identity(Path('/usr/bin/python3.14'))
    save(run, 'PYTHON_IDENTITY.original.json', python)
    if (python['bytes'], python['sha256']) != (7477160, '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'):
        raise ValueError('Original fixed ROG Python identity')
    free = shutil.disk_usage(ROOT).free
    save(run, 'RESOURCE_ADMISSION.json', {'free_bytes': free,
         'required_free_bytes': 768 * 1024**2, 'one_cargo_job': True})
    if free < 768 * 1024**2:
        raise RuntimeError('Bounded build disk admission')

    vendor_rows = vendor(run, main_lock)
    save(run, 'VENDOR_MANIFEST.json', {'packages': vendor_rows,
        'network_downloads': 0, 'production_cache_writes': 0,
        'checksums_from_fixed_main_lock': True})
    workspace = run / 'build'
    workspace.mkdir(exist_ok=False)
    shutil.copytree(source / 'pinned_main/codex-rs/hepta-types', workspace / 'hepta-types')
    worker = workspace / 'worker'
    shutil.copytree(source / 'rust', worker)
    put(workspace / 'Cargo.toml', (source / 'compile/WORKSPACE_Cargo.toml').read_bytes(), durable=False)
    put(workspace / 'Cargo.lock', original_lock, durable=False)
    cargo_home = run / 'cargo_home'; cargo_home.mkdir()
    config = ('[net]\noffline = true\n[source.crates-io]\nreplace-with = "pinned-local"\n'
              '[source.pinned-local]\ndirectory = ' + json.dumps(str(run / 'vendor')) + '\n')
    put(cargo_home / 'config.toml', config.encode())
    if Path('/.cargo/config').exists() or Path('/.cargo/config.toml').exists():
        raise ValueError('Unplanned root Cargo configuration')
    save(run, 'WORKSPACE_TRANSFORMATION.json', {
        'hepta_types_complete_crate_unchanged': True,
        'two_prior_rust_contracts_unchanged': True,
        'original_full_workspace_not_built': True,
        'wrapper_members': ['hepta-types', 'worker'],
        'package_lints_sha2_and_dev_profile_from_original': True,
        'new_worker_crate': 'Real NativeExecutionAdapter, CAS body decoder, subprocess, complete artifacts and receipts; libc uses the fixed main lock.',
        'full_main_lock_seed': {'bytes': len(original_lock), 'sha256': sha(original_lock)},
        'cwd_is_root_to_exclude_ancestor_cargo_configs': True,
        'cargo_home_is_new_owned_directory': str(cargo_home),
        'registry_source_replacement': 'exact cached archives verified against fixed main lock',
    })
    env = {'PATH': str(TOOLBIN) + ':/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'CARGO_HOME': str(cargo_home), 'CARGO_TARGET_DIR': str(run / 'target'),
           'CARGO_NET_OFFLINE': 'true', 'CARGO_BUILD_JOBS': '1', 'CARGO_INCREMENTAL': '0',
           'RUSTC': str(TOOLBIN / 'rustc'), 'RUST_BACKTRACE': '0',
           'WORKER_TEST_ROOT': str(run / 'worker_test_runs'), 'WORKER_SOURCES': str(source / 'python'),
           'WORKER_PYTHON': '/usr/bin/python3.14'}
    (run / 'worker_test_runs').mkdir(exist_ok=False)
    common = [str(TOOLBIN / 'cargo'), '--color', 'never']
    metadata = command(run, 'CARGO_METADATA', common + [
        'metadata', '--offline', '--format-version', '1',
        '--manifest-path', str(workspace / 'Cargo.toml')], env, 30)
    meta = json.loads((run / 'CARGO_METADATA.stdout.original').read_bytes())
    package_paths = {p['name']: p['manifest_path'] for p in meta['packages'] if p['source'] is None}
    if package_paths != {
        'codex-hepta-types': str(workspace / 'hepta-types/Cargo.toml'),
        'codex-hepta-bounded-numeric-worker-proposal': str(worker / 'Cargo.toml'),
    }:
        raise ValueError('Real local package path binding')
    resolved_bytes = (workspace / 'Cargo.lock').read_bytes()
    put(run / 'Cargo.lock.resolved.original', resolved_bytes)
    resolved = tomllib.loads(resolved_bytes.decode())
    originals = {(p['name'], p['version']): p for p in main_lock['package']}
    selected = []
    for p in resolved['package']:
        if p['name'] in package_paths:
            if p['version'] != '0.0.0' or 'source' in p:
                raise ValueError('Local package identity')
            continue
        key = (p['name'], p['version'])
        if key not in CRATES or key not in originals or p.get('source') != originals[key].get('source') or p.get('checksum') != originals[key].get('checksum'):
            raise ValueError('Resolved package is not exact fixed-main package')
        selected.append({'name': p['name'], 'version': p['version'], 'checksum': p['checksum']})
    if len(selected) != len(CRATES):
        raise ValueError('Unexpected resolved default-feature closure')
    save(run, 'RESOLVED_LOCK_CHECK.json', {
        'passed': True, 'registry_packages': selected,
        'root_packages': package_paths, 'versions_and_checksums_match_fixed_main': True,
        'full_main_feature_unification_claimed': False,
        'resolved_lock': identity(workspace / 'Cargo.lock'),
    })
    result = command(run, 'CARGO_TEST', common + [
        'test', '--offline', '--locked', '--jobs', '1', '--message-format=json-render-diagnostics',
        '--manifest-path', str(workspace / 'Cargo.toml'),
        '--package', 'codex-hepta-bounded-numeric-worker-proposal',
        '--test', 'worker_integration', '--', '--test-threads=1', '--nocapture'], env, 150)
    # Actual test output is preserved above before parsing it.
    stdout = (run / 'CARGO_TEST.stdout.original').read_bytes()
    if b'test result: ok. 17 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' not in stdout:
        raise ValueError('Exact seventeen worker integration tests did not report success')
    executable_rows = []
    for line in stdout.splitlines():
        if not line.startswith(b'{'):
            continue
        item = json.loads(line)
        if item.get('reason') == 'compiler-artifact' and item.get('executable'):
            path = Path(item['executable'])
            if not path.is_relative_to(run / 'target'):
                raise ValueError('Compiled test artifact escaped owned target')
            if item['target']['name'] == 'worker_integration':
                got = identity(path)
                copy = put(run / 'retained_binary' / path.name, path.read_bytes())
                if (copy['bytes'], copy['sha256']) != (got['bytes'], got['sha256']):
                    raise ValueError('Retained test executable differs')
                executable_rows.append({'source_path': str(path), 'identity': got, 'retained': copy})
    if len(executable_rows) != 1:
        raise ValueError('Exactly one actual worker-test executable required')
    save(run, 'COMPILED_ARTIFACTS.json', {'test_executables': executable_rows})
    if (workspace / 'Cargo.lock').read_bytes() != resolved_bytes:
        raise ValueError('Locked compile changed lockfile')
    for row in json.loads((source / 'PINNED_SOURCE_MANIFEST.json').read_bytes())['members']:
        prefix = 'codex-rs/hepta-types/'
        if row['path'].startswith(prefix):
            got = identity(workspace / 'hepta-types' / row['path'][len(prefix):])
            if (got['bytes'], got['sha256']) != (row['bytes'], row['sha256']):
                raise ValueError('Compiled real hepta-types source changed')
    for original in (source / 'rust').rglob('*'):
        if original.is_file():
            built = worker / original.relative_to(source / 'rust')
            if built.read_bytes() != original.read_bytes():
                raise ValueError('Compiled worker source changed')
    return {'metadata': metadata, 'cargo_test': result, 'tests_passed': 17,
            'compiled_real_types': True, 'stub_types': False,
            'research_calls': 0, 'target_reads': 0, 'main_edits': 0, 'git_invocations': 0,
            'registered_in_main': False, 'actual_test_process_dispatch': True, 'scientific_backend_dispatches': 0,
            'full_main_ci_claimed': False, 'scientific_qualification_claimed': False}


def archive_evidence(source, run):
    # Preserve all authored/pinned source and every control/stream plus the
    # actual worker-test executable. Cargo intermediates and vendored cache
    # expansion remain on disk, with original archive/file hashes in controls.
    # One rejection test intentionally leaves a CAS symlink. Never follow it
    # as an input original: preserve the actual link text and lstat as data.
    links = []
    for path in run.rglob('*'):
        if path.is_symlink():
            rel = path.relative_to(run)
            target = os.readlink(path)
            if rel.parts[0] != 'worker_test_runs' or not path.resolve().is_relative_to(run / 'worker_test_runs'):
                raise ValueError('Unexpected link outside explicit rejection fixtures')
            st = path.lstat()
            links.append({'path': rel.as_posix(), 'link_target': target,
                          'mode': stat.S_IMODE(st.st_mode), 'nlink': st.st_nlink,
                          'target_followed_for_archive': False})
    save(run, 'REJECTED_SYMLINKS.original.json', {'links': links})
    selected = []
    for path in source.rglob('*'):
        if path.is_file():
            selected.append((path, 'source/' + path.relative_to(source).as_posix()))
    excluded = {'build', 'target', 'vendor', 'registry_archives', 'cargo_home'}
    for path in run.rglob('*'):
        if not path.is_symlink() and path.is_file() and not (set(path.relative_to(run).parts[:1]) & excluded):
            selected.append((path, 'run_v1/' + path.relative_to(run).as_posix()))
    members = [{'name': name, **identity(path)} for path, name in sorted(selected, key=lambda x: x[1])]
    save(ROOT, 'EVIDENCE_FILE_MANIFEST.json', {'members': members,
        'scope': 'all source, regular artifact originals, command streams, one test binary; rejected symlink originals retained as link text/lstat',
        'excluded_reconstructible_or_temporary_directories': sorted(excluded)})
    archive = ROOT / 'COMPILATION_EVIDENCE.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path, name in sorted(selected, key=lambda x: x[1]):
            z.write(path, name)
        z.write(ROOT / 'EVIDENCE_FILE_MANIFEST.json', 'EVIDENCE_FILE_MANIFEST.json')
    with archive.open('rb') as f:
        os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or len(z.namelist()) != len(members) + 1:
            raise ValueError('Evidence archive complete CRC/member verification')
        for row in members:
            raw = z.read(row['name'])
            if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
                raise ValueError('Evidence archive byte/SHA mismatch')
    return save(ROOT, 'ARCHIVE_RECEIPT.json', {'archive': identity(archive),
        'path': str(archive), 'members': len(members) + 1,
        'all_members_crc_sha256_eof_verified': True})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    if any(p.is_symlink() for p in (ROOT, *ROOT.parents)) or ROOT.resolve() != ROOT:
        raise ValueError('Owned absolute nonsymlink root')
    start = time.monotonic(); run = ROOT / 'run_v1'
    run.mkdir(exist_ok=False)
    source = None; manifest = None; answer = None; error = None; finalize_errors = []
    try:
        source, manifest, before, archive_id = materialize(Path(args.archive), args.sha256)
        save(run, 'SOURCE_BEFORE.json', {'members': before, 'archive': archive_id})
        answer = build(source, run)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        save(run, 'FAILURE.original.json', error)
    finally:
        if source is not None and manifest is not None:
            try:
                save(run, 'SOURCE_AFTER.json', {'members': source_rows(source, manifest), 'unchanged': True})
            except BaseException as exc:
                finalize_errors.append({'stage': 'source_after', 'type': type(exc).__name__, 'message': str(exc)})
        report = {'schema': 'hepta.bounded-worker.contract-integration.actual.v1',
            'passed': error is None and not finalize_errors, 'error': error,
            'finalization_errors': finalize_errors, 'result': answer,
            'wall_seconds': time.monotonic() - start,
            'scope': 'real main types, actual artifact inspection/process integration, seventeen tests; zero scientific backend calls'}
        save(run, 'RESULT.json', report)
        try:
            if source is not None:
                archive_evidence(source, run)
        except BaseException as exc:
            finalize_errors.append({'stage': 'archive', 'type': type(exc).__name__, 'message': str(exc)})
            save(ROOT, 'FINALIZATION_FAILURE.json', finalize_errors)
        print(json.dumps({'passed': error is None and not finalize_errors,
            'output_root': str(ROOT), 'result': identity(run / 'RESULT.json'),
            'finalization_errors': finalize_errors}, sort_keys=True), flush=True)
    return 0 if error is None and not finalize_errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
