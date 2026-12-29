"""Create-only ROG source staging. No Hepta import, test, Core, or native call."""

from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

sys.dont_write_bytecode = True


def need(ok, why):
    if not ok:
        raise ValueError(why)


def raw_pin(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked(path, expected):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and path.resolve(strict=True) == path and not before.st_mode & 0o022,
         'ordinary pinned input required: ' + str(path))
    raw = path.read_bytes(); after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, k) == getattr(after, k) for k in fields), 'input changed while read')
    need(raw_pin(raw) == expected, 'input pin differs: ' + str(path))
    return raw


def create(path, raw):
    need(len(raw) <= 8 << 20, 'bounded stage output')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    path.chmod(0o600)
    return raw_pin(raw)


def verify_map(root, entries):
    for name, expected in entries.items():
        checked(root / name, expected)


def package_inventory(root):
    found = {}
    for path in sorted((root / 'hepta').rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts and path.suffix != '.pyc',
             'source package changed or cache appeared')
        if path.is_file():
            raw = path.read_bytes(); found[str(path.relative_to(root))] = raw_pin(raw)
    return found


def dependency_inventory(root):
    found = {}
    for path in sorted(root.rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts and path.suffix != '.pyc',
             'dependency closure changed or cache appeared')
        if path.is_file():
            found[str(path.relative_to(root))] = raw_pin(path.read_bytes())
    return found


def main():
    need(sys.flags.isolated and sys.flags.no_site and len(sys.argv) == 1, 'exact isolated stage entry')
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    p_raw = (here / 'ENTRY_PROTOCOL.json').read_bytes(); p = json.loads(p_raw)
    inputs_raw = checked(here / 'INPUTS.json', p['inputs']); inputs = json.loads(inputs_raw)
    need(p['schema'] == 'hepta.core-budget.engineering-protocol.v1', 'stage protocol schema')
    need(str(here) == p['remote_directory'], 'stage owning directory')
    output = here / 'stage_q1'; output.mkdir(mode=0o700)
    source = here / 'hepta_source'; need(not source.exists(), 'source copy must be new')
    need(str(source) == p['research_source'], 'fixed isolated source destination')
    start, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.core-budget.stage-result.v1', 'passed': False,
              'phase': 'preflight', 'protocol': raw_pin(p_raw), 'inputs': raw_pin(inputs_raw),
              'Hepta_imports': 0, 'tests': 0, 'Core': 0, 'native': 0, 'full_ldl': 0}
    original = Path(p['original_source'])
    def expire(*_):
        raise TimeoutError('fixed source-staging resource bound')
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    signal.alarm(60)
    try:
        need(sys.executable == p['environment']['executable']
             and sys.version == p['environment']['python'], 'exact original interpreter')
        need(str(Path(sys.executable).resolve(strict=True)) == p['environment']['resolved_executable'],
             'resolved interpreter identity')
        checked(p['environment']['resolved_executable'], p['environment']['python_binary'])
        need(not any(k.startswith('HEPTA_HIA_') for k in os.environ), 'no ambient native selector')
        verify_map(here, p['entry_sources'])
        verify_map(here / 'frozen', inputs['frozen_files'])
        verify_map(original, inputs['original_files'])
        old_package = package_inventory(original)
        need(old_package == inputs['original_package'], 'exact original 310 package inventory')
        old_digest = sha256(canonical({k: v['sha256'] for k, v in old_package.items()})).hexdigest()
        need(len(old_package) == 310 and old_digest == p['original_package_sha256'], 'original package digest')
        dep = p['dependencies']
        dep_raw = checked(dep['inventory'], dep['inventory_identity'])
        need(dep_raw == checked(here / 'reference/COORDINATOR_SYSTEM_DEPENDENCIES.json',
                               dep['inventory_identity']), 'same dependency inventory bytes')
        inventory = json.loads(dep_raw)
        active = {name: {k: inventory['files'][name][k] for k in ('bytes', 'sha256')}
                  for name in dep['active_files']}
        verify_map(Path(dep['root']), active)
        need(dependency_inventory(Path(dep['root'])) == active, 'exact dependency closure inventory')
        source.mkdir(mode=0o700)
        target = dict(inputs['original_files'])
        for relative, expected in sorted(inputs['original_files'].items()):
            overlay = inputs['overlay_files'].get(relative)
            raw = (checked(here / 'frozen/overlay' / relative, overlay) if overlay is not None
                   else checked(original / relative, expected))
            create(source / relative, raw); target[relative] = raw_pin(raw)
        for relative in sorted(set(inputs['overlay_files']) - set(target)):
            raw = checked(here / 'frozen/overlay' / relative, inputs['overlay_files'][relative])
            create(source / relative, raw); target[relative] = raw_pin(raw)
        verify_map(source, target)
        new_package = package_inventory(source)
        expected_package = {k: v for k, v in target.items() if k.startswith('hepta/')}
        need(new_package == expected_package and len(new_package) == 311, 'new isolated 311 package')
        need(dependency_inventory(source) == target, 'exact isolated full source inventory')
        result.update(phase='staged', original_package=old_package, research_package=new_package,
            original_support={k:v for k,v in inputs['original_files'].items() if not k.startswith('hepta/')},
            research_support={k:v for k,v in target.items() if not k.startswith('hepta/')},
            dependencies=active, original_package_sha256=old_digest,
            research_package_sha256=sha256(canonical({k:v['sha256'] for k,v in new_package.items()})).hexdigest(),
            research_source=str(source), original_source=str(original))
        verify_map(original, inputs['original_files']); verify_map(source, target)
        verify_map(Path(dep['root']), active); verify_map(here, p['entry_sources'])
        need(package_inventory(original) == old_package, 'original package after inventory')
        need(package_inventory(source) == new_package, 'research package after inventory')
        need(dependency_inventory(source) == target, 'research full source after inventory')
        need(dependency_inventory(Path(dep['root'])) == active, 'dependency closure after inventory')
        verify_map(here / 'frozen', inputs['frozen_files'])
        need((here / 'ENTRY_PROTOCOL.json').read_bytes() == p_raw, 'protocol after')
        need((here / 'INPUTS.json').read_bytes() == inputs_raw, 'inputs after')
        result.update(passed=True, phase='completed', all_inputs_after_match=True)
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        result['wall_seconds'] = time.monotonic() - start
        result['cpu_seconds'] = time.process_time() - cpu
        result['max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['limits'] = {'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
                            'CPU': list(resource.getrlimit(resource.RLIMIT_CPU))}
        identity = create(output / 'STAGE_RESULT.json', canonical(result) + b'\n')
    print(json.dumps({'passed': result['passed'], 'path': str(output/'STAGE_RESULT.json'), 'identity': identity}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
