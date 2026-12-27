#!/usr/bin/env python3
"""Restore one missing official Z3 library in the already-pinned HIA venv.

Existing package files and checker/worker sources may not change. No process
restart, environment override, package upgrade or admission-rule edit occurs.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import traceback
import zipfile

PREFIX = Path('/home/qian/hepta-hia-release-321daf28-6d5c/venv')
PACKAGE = PREFIX / 'lib/python3.12/site-packages/z3'
WHEEL = Path('/home/qian/hepta-circuit-stability-4379076-20261210/z3-private/z3_solver.whl')
WHEEL_PIN = '7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e'
LIBRARY_PIN = '56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3'
SOURCE = Path('/home/qian/hepta-hia-release-2598f430-6d5c/hepta/hepta')
SOURCE_PINS = {
    # Exact file identities; service installation aggregate identities are separate.
    'hia_agent_worker.py': '0f24552a961dd7a3eb3b27fe0fa76f5f52e16b9420d09ea89b58f6e4d1b3a6da',
    'hia_agent_service.py': '30c7a8ef473ac2f39e1a5c96f351218b4e45537a6750150d07a9287516297523',
    'hia_safe_core.py': 'e5b5bc6d495a42b9373270c28b6969e0223c622091220780aa14a2fa5a0e6ba5',
}
ROOT = Path('/home/qian/hepta-circuit-stability-4379076-20261210/service-dependency-repair-001')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    result = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            result.update(chunk)
    return result.hexdigest()


def save(name, value):
    with (ROOT / name).open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def inventory():
    rows = {}
    paths = sorted(PACKAGE.rglob('*'))
    require(len(paths) <= 4096, 'package inventory bound')
    for path in paths:
        require(not path.is_symlink(), 'unexpected package symlink')
        if path.is_file():
            require(path.stat().st_size <= 128 * 1024 * 1024, 'package member size bound')
            rows[str(path.relative_to(PACKAGE))] = {
                'bytes': path.stat().st_size, 'sha256': digest(path),
                'mode': oct(path.stat().st_mode & 0o777),
            }
    return rows


def source_identity():
    return {name: digest(SOURCE / name) for name in SOURCE_PINS}


def main():
    ROOT.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = dict(schema='hepta.hia.service-z3-missing-payload-repair.v1',
                  status='started', target=str(PACKAGE / 'lib/libz3.so'),
                  modified_existing_files=False, service_restart=False,
                  environment_override=False, source_sha256=sys.argv[1],
                  created_native_library=False)
    try:
        require(Path(sys.prefix) == PREFIX, 'wrong Python environment')
        require(sys.flags.ignore_environment and sys.flags.no_user_site and sys.dont_write_bytecode,
                'retain official -B -E -s isolation')
        require(PACKAGE.is_dir() and not PACKAGE.is_symlink(), 'package directory')
        target = PACKAGE / 'lib/libz3.so'
        require(not target.exists() and not target.is_symlink(), 'target already exists; no replacement allowed')
        require(digest(WHEEL) == WHEEL_PIN, 'official wheel digest mismatch')
        before = inventory()
        sources = source_identity()
        require(sources == SOURCE_PINS, 'installed checker/worker/backend changed')
        system_path = Path('/lib/x86_64-linux-gnu/libz3.so')
        system_before = digest(system_path)
        save('BEFORE.json', dict(package=before, sources=sources,
                                 system_library_sha256=system_before, target_absent=True,
                                 wheel_sha256=WHEEL_PIN))
        with zipfile.ZipFile(WHEEL) as archive:
            expected_python = {
                name[len('z3/'):]: sha256(archive.read(name)).hexdigest()
                for name in archive.namelist()
                if name.startswith('z3/') and name.endswith('.py')
            }
            actual_python = {name: value['sha256'] for name, value in before.items()
                             if name.endswith('.py')}
            require(actual_python == expected_python, 'installed Python package differs from official wheel')
            info = archive.getinfo('z3/lib/libz3.so')
            require(info.file_size <= 128 * 1024 * 1024, 'native library size bound')
            raw = archive.read(info)
        require(sha256(raw).hexdigest() == LIBRARY_PIN, 'official native library identity mismatch')
        staged = ROOT / 'libz3.so.staged'
        with staged.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(staged, 0o755)
        if not target.parent.exists():
            target.parent.mkdir(mode=0o755, parents=False, exist_ok=False)
        require(target.parent.is_dir() and not target.parent.is_symlink(), 'library directory')
        # Atomic create-only publication; a racing existing target is never replaced.
        os.link(staged, target, follow_symlinks=False)
        result['created_native_library'] = True
        staged.unlink()
        descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        after = inventory()
        require({name: value for name, value in after.items() if name != 'lib/libz3.so'} == before,
                'existing package file changed')
        require(source_identity() == sources and digest(system_path) == system_before,
                'checker, worker, backend or system library changed')
        require(after['lib/libz3.so']['sha256'] == LIBRARY_PIN and target.stat().st_nlink == 1,
                'published library identity/link count')
        import z3
        require(z3.get_version_string() == '4.15.4', 'solver version after repair')
        function = z3.z3core.Z3_get_version.__defaults__[0].f
        libraries = [item for item in function._objects.values() if hasattr(item, '_name')]
        require(len(libraries) == 1, 'ambiguous loaded solver')
        loaded = Path(libraries[0]._name).resolve(strict=True)
        require(loaded == target.resolve(strict=True), 'normal import did not use restored package library')
        save('AFTER.json', dict(package=after, sources=source_identity(),
                                system_library_sha256=digest(system_path),
                                loaded_library=str(loaded), solver_version=z3.get_version_string()))
        result.update(status='repaired_missing_official_package_payload',
                      solver_version=z3.get_version_string(), library_sha256=LIBRARY_PIN,
                      wheel_sha256=WHEEL_PIN, package_files_preserved=len(before),
                      bytes_created=len(raw), sources_unchanged=sources,
                      system_library_unchanged=True)
        code = 0
    except Exception as error:
        result.update(status='failed', error=dict(type=type(error).__name__,
                      message=str(error), traceback=traceback.format_exc()))
        code = 2
    save('RESULT.json', result)
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
