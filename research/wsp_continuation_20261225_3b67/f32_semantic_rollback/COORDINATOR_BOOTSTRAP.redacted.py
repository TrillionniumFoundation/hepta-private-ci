#!/usr/bin/env python3
"""Enable only the pinned private JSON-schema dependency closure, then run q2."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path('${OPERATOR_HOME}/hepta-wsp-3b67/native_route_v1/semantic_loop_recovery_v2')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    started = time.monotonic()
    need(sys.flags.isolated and sys.flags.no_site, 'isolated coordinator interpreter')
    need(Path(__file__).resolve() == ROOT / 'COORDINATOR_BOOTSTRAP.py', 'fixed bootstrap path')
    need(args.protocol.resolve() == ROOT / 'PROTOCOL.json', 'fixed recovery protocol')
    raw = args.protocol.read_bytes()
    p = json.loads(raw)
    need(pin(Path(__file__).read_bytes()) == p['new_sources']['COORDINATOR_BOOTSTRAP.py'], 'bootstrap source pin')
    need(p['operation_root'] == str(ROOT / 'run_q2') and
         p['operation_key'] == 'wsp-3b67-f32-semantic-rollback-q2', 'distinct recovery identity')
    manifest_raw = (ROOT / 'reference/COORDINATOR_SYSTEM_DEPENDENCIES.json').read_bytes()
    need(pin(manifest_raw) == p['local_inputs']['reference/COORDINATOR_SYSTEM_DEPENDENCIES.json'], 'original dependency inventory')
    manifest = json.loads(manifest_raw)
    need(sys.version == manifest['python'] and sys.executable == '/usr/bin/python3', 'original dependency interpreter')
    dependency_root = ROOT / 'dependencies'
    need(dependency_root.resolve(strict=True) == dependency_root and
         stat.S_IMODE(dependency_root.stat().st_mode) == 0o700 and
         dependency_root.stat().st_uid == os.getuid(), 'private dependency root')
    expected = p['coordinator_dependencies']['active_files']
    actual, directories = set(), set()
    for path in dependency_root.rglob('*'):
        info = path.lstat()
        need(path.resolve(strict=True) == path and info.st_uid == os.getuid() and
             (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)), 'no linked or foreign dependency entries')
        (directories if stat.S_ISDIR(info.st_mode) else actual).add(str(path.relative_to(dependency_root)))
    need(actual == set(expected), 'complete dependency closure; no extra importable files')
    expected_directories = {str(parent) for name in expected for parent in Path(name).parents if str(parent) != '.'}
    need(directories == expected_directories, 'no unpinned dependency directories')
    for name in expected:
        path = dependency_root / name
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid() and
             path.resolve(strict=True) == path, 'ordinary private dependency')
        need(pin(path.read_bytes()) == {key: manifest['files'][name][key] for key in ('bytes', 'sha256')},
             'dependency byte pin: ' + name)
    need(not any(name in sys.modules for name in ('jsonschema', 'torch', 'numpy')), 'no previous third-party imports')
    sys.path.insert(0, str(dependency_root))
    receipt = {'schema': 'hepta.semantic-coordinator-private-dependencies.v1',
               'protocol': pin(raw), 'bootstrap_source': pin(Path(__file__).read_bytes()),
               'dependency_inventory': pin(manifest_raw), 'files_verified': len(expected),
               'dependency_root': str(dependency_root), 'global_site_enabled': False,
               'original_Torch_source_changed': False, 'owned_HIA_calls': 0, 'model_forwards': 0}
    if args.check_only:
        import importlib.metadata
        from jsonschema import Draft202012Validator, ValidationError
        versions = {name: importlib.metadata.version(name) for name in p['coordinator_dependencies']['versions']}
        need(versions == p['coordinator_dependencies']['versions'], 'actual required dependency versions')
        validator = Draft202012Validator({'type': 'object', 'properties': {'n': {'type': 'integer', 'minimum': 0}},
                                         'required': ['n'], 'additionalProperties': False})
        validator.validate({'n': 1})
        refused = False
        try:
            validator.validate({'n': -1})
        except ValidationError:
            refused = True
        need(refused, 'actual invalid schema case refused')
        loaded = {}
        for name, module in sys.modules.copy().items():
            origin = getattr(module, '__file__', None)
            if not origin:
                continue
            path = Path(origin)
            if path.is_relative_to(dependency_root):
                relative = str(path.relative_to(dependency_root))
                need(relative in expected, 'only pinned modules loaded')
                loaded[name] = relative
            else:
                need('dist-packages' not in path.parts and 'site-packages' not in path.parts,
                     'no system or user third-party site import')
        need('torch' not in sys.modules and 'numpy' not in sys.modules, 'no numeric import during dependency qualification')
        receipt.update(passed=True, versions=versions, loaded_dependencies=loaded,
                       valid_case_passed=True, invalid_case_refused=True, check_only=True,
                       wall_seconds=time.monotonic() - started)
        print(json.dumps(receipt, sort_keys=True), flush=True)
        return 0
    receipt.update(check_only=False, wall_seconds=time.monotonic() - started)
    with (ROOT / 'COORDINATOR_START.json').open('x') as stream:
        stream.write(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    source = ROOT / 'RUN_LOOP.py'
    need(pin(source.read_bytes()) == p['new_sources']['RUN_LOOP.py'], 'unchanged reviewed coordinator source')
    sys.argv = [str(source), '--protocol', str(args.protocol)]
    runpy.run_path(str(source), run_name='__main__')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
