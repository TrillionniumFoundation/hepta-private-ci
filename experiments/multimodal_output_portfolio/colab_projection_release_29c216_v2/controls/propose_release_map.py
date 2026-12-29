"""Make a reviewable new allowlist object; never install or activate it.

Consumes one exact operator-provided original map. Old registry entries and
the old observation code, job IDs and command scope are retained. Only the
current release/control selection and their explicit identities are new.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'owned-projection-29c21622-v2'
CONTROL_LABEL = 'owned-projection-control-29c21622-v2'
RELEASE_PATH = '/home/qian-qi/.hepta-colab-releases/' + LABEL
CONTROL_PATH = '/home/qian-qi/.hepta-colab-releases/' + CONTROL_LABEL
MAP_OBSERVED = {'bytes': 34477, 'sha256': 'd97069db34490c3198e1acc5074665ca2df925a5f7a5319e7d27327352ee28e6'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def identity(value):
    return {'bytes': len(value), 'sha256': sha256(value).hexdigest()}


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate field in actual map')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'Nonfinite metadata'))


def whole(path, maximum, expected=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, 'Canonical input path')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and 0 <= first.st_size <= maximum, 'Finite original file')
        raw = stream.read(maximum + 1)
        last = os.fstat(stream.fileno())
    now = path.stat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(first, k) == getattr(last, k) == getattr(now, k) for k in fields)
         and len(raw) == first.st_size, 'Full original stable through EOF')
    need(expected is None or identity(raw) == expected, 'Exact source/map bytes')
    return raw


def write(path, raw):
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need(whole(path, len(raw)) == raw, 'Full proposal readback')
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def digest(domain, value):
    return sha256(domain.encode('ascii') + b'\0' + canonical(value)).hexdigest()


def proposal(original, files):
    need(type(original) is dict and set(original) == {'schema', 'original_routing', 'observation'}
         and type(original['schema']) is int and original['schema'] == 3,
         'Exact observed schema-3 map; no lossy projection accepted')
    prior = original['original_routing']
    need(set(prior) == {'schema', 'job_registry', 'control'} and prior['schema'] == 2,
         'Observed schema-2 scientific registry and manage closure')
    registry = prior['job_registry']
    need(set(registry) == {'schema', 'current', 'releases'} and registry['schema'] == 1
         and 1 <= len(registry['releases']) < 16, 'Existing finite release registry')
    old_current = registry['current']
    base = registry['releases'][old_current]
    control = prior['control']
    parent = parse(whole(ROOT / 'metadata/PARENT_RELEASE_PINS.json', 1 << 20))
    parent_rows = parent['files'] if isinstance(parent, dict) and 'files' in parent else parent
    parent_files = {name: row['sha256'] for name, row in parent_rows.items()}
    need(control['files'] == parent_files and control['base_job_release'] == old_current
         and control['base_job_release_sha256'] == digest('hepta.colab.job-release.v1', base),
         'The entire parent source is the actual selected manage closure')
    need(re.fullmatch('[0-9a-f]{64}', base['python_sha256']) is not None
         and Path(base['python']).is_absolute(), 'Retain the real SDK interpreter identity')
    need(LABEL not in registry['releases'] and CONTROL_LABEL not in registry['releases'],
         'New release labels only')
    directories = [r['directory'] for r in registry['releases'].values()]
    directories += [control['directory'], original['observation']['directory']]
    for path in (RELEASE_PATH, CONTROL_PATH):
        p = Path(path)
        need(all(p != Path(q) and p not in Path(q).parents and Path(q) not in p.parents
                 for q in directories), 'Disjoint new release directories')
    need(files['remote_runner.py'] not in {r['runner_sha256'] for r in registry['releases'].values()},
         'New explicit runner identity, never reinterpret an old job')
    new = deepcopy(original)
    route = new['original_routing']
    new_release = {'directory': RELEASE_PATH, 'python': base['python'],
                   'python_sha256': base['python_sha256'],
                   'runner_sha256': files['remote_runner.py'], 'files': files}
    route['job_registry']['releases'][LABEL] = new_release
    route['job_registry']['current'] = LABEL
    new_control = {'schema': 'hepta-colab-control-release-v1', 'label': CONTROL_LABEL,
        'base_job_release': LABEL,
        'base_job_release_sha256': digest('hepta.colab.job-release.v1', new_release),
        **new_release, 'directory': CONTROL_PATH}
    new_control['sha256'] = digest('hepta.colab.control-closure.v1', new_control)
    route['control'] = new_control
    observation = new['observation']
    # The unchanged old observation remains restricted to its actual old jobs.
    observation['base_routing_sha256'] = digest('hepta.colab.original-routing.v1', route)
    observation['sha256'] = digest('hepta.colab.observation-closure.v1',
        {k: v for k, v in observation.items() if k != 'sha256'})
    need(all(route['job_registry']['releases'][k] == v
             for k, v in registry['releases'].items()), 'Every old release entry preserved')
    need({k: v for k, v in observation.items() if k not in ('sha256', 'base_routing_sha256')} ==
         {k: v for k, v in original['observation'].items() if k not in ('sha256', 'base_routing_sha256')},
         'No change to old observation code, job identities, account or command scope')
    return new


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--original-map', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    raw = whole(Path(args.original_map), 2 << 20, MAP_OBSERVED)
    manifest_raw = whole(ROOT / 'metadata/RELEASE_MANIFEST.json', 1 << 20)
    manifest = parse(manifest_raw)
    files = {}
    for name, pin in manifest['files'].items():
        need(re.fullmatch('[A-Za-z0-9_]+[.]py', name) is not None, 'Flat exact Python closure')
        whole(ROOT / 'release' / name, 2 << 20, pin)
        files[name] = pin['sha256']
    proposed = proposal(parse(raw), files)
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve() == output.parent,
         'New private local review directory')
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'ORIGINAL_MAP.json', raw)
    write(output / 'PROPOSED_MAP.json', canonical(proposed))
    report = {'schema': 'ndu.colab-projection.map-proposal.v1',
        'original': identity(raw), 'proposed': identity(canonical(proposed)),
        'release_manifest': identity(manifest_raw), 'new_release': RELEASE_PATH,
        'new_control': CONTROL_PATH, 'old_releases_unchanged': True,
        'old_observation_scope_and_source_unchanged': True,
        'map_installed': False, 'source_installed': False, 'provider_calls': 0,
        'credential_reads': 0, 'unknown_ledger_edits': 0}
    write(output / 'RESULT.json', canonical(report))
    print(canonical(report).decode())


if __name__ == '__main__':
    main()
