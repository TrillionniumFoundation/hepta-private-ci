"""Exact local binding and metadata checks; never import qualification code."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys

from actions_io import bounded_read

REQUEST = 'ndu-joint-mass26-actual-local-ca8ebade3ce1-v1'
CAPS = {'cpu_affinity': 1, 'as_bytes': 536870912, 'file_bytes': 2097152,
        'science_files': 120, 'science_bytes': 25165824,
        'output_files': 128, 'output_bytes': 33554432, 'host_text_bytes': 131072,
        'static_source_bytes': 2097152,
        'internal_seconds': 45, 'tree_seconds': 60, 'outer_seconds': 90}
ACTIVE = {'RUN_LOCAL.py', 'local_driver.py', 'local_binding.py', 'result_checks.py',
          'actions_io.py', 'completion_supervisor.py'}
FREEZE_SHA = '376d4c9f337ced6e75d0b82d4acb05a67dec6e462f6c2e0c63669f6ae29160cc'


def absolute(value, exists=True):
    path = Path(value)
    if (not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents))
            or path.resolve(strict=exists) != path):
        raise ValueError('ABSOLUTE_UNLINKED_CANONICAL_PATH')
    return path


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def match(raw, expected):
    if any(pin(raw)[key] != expected[key] for key in ('bytes', 'sha256')):
        raise ValueError('EXACT_ORIGINAL_IDENTITY')


def arguments():
    parser = argparse.ArgumentParser()
    for name in ('run', 'run-sha256', 'authorization', 'authorization-sha256'):
        parser.add_argument('--' + name, required=True)
    return parser.parse_args()


def load_binding(args):
    raw = bounded_read(absolute(args.run), 262144)
    if pin(raw)['sha256'] != args.run_sha256:
        raise ValueError('RUN_SHA256')
    run = json.loads(raw)
    if (run.get('schema') != 'hepta.joint26.local-run.v1'
            or run.get('request_id') != REQUEST or run.get('caps') != CAPS
            or run.get('source_gate_status') != 'ROOT_ACCEPTED'
            or run.get('execution_route') != 'local_executor'
            or run.get('maximum_scientific_executions') != 1
            or run.get('external_data_inputs') != []
            or run.get('actions_activation') is not False):
        raise ValueError('RUN_CONTRACT')
    auth_raw = bounded_read(absolute(args.authorization), 65536)
    if pin(auth_raw)['sha256'] != args.authorization_sha256:
        raise ValueError('AUTHORIZATION_SHA256')
    auth = json.loads(auth_raw)
    if (auth.get('schema') != 'hepta.joint26.local-execution-authorization.v1'
            or auth.get('authorized') is not True or auth.get('request_id') != REQUEST
            or auth.get('run') != pin(raw) or auth.get('caps') != CAPS
            or auth.get('maximum_scientific_executions') != 1):
        raise ValueError('EXACT_ROOT_AUTHORIZATION_REQUIRED')
    here = Path(__file__).resolve(strict=True).parent
    if absolute(run['transport_root']) != here or Path.cwd().resolve(strict=True) != here:
        raise ValueError('TRANSPORT_CWD')
    prerequisites, total = [], 0
    if not 1 <= len(run['prerequisite_files']) <= 16:
        raise ValueError('PREREQUISITE_COUNT')
    for row in run['prerequisite_files']:
        body = bounded_read(absolute(row['path']))
        match(body, row)
        total += len(body)
        prerequisites.append({'path': row['path'], **pin(body)})
    if total > 4194304:
        raise ValueError('PREREQUISITE_BYTES')
    support_total = 0
    for row in run['support_files']:
        body = bounded_read(absolute(row['path']))
        match(body, row)
        support_total += len(body)
    static_total = (sum(r['bytes'] for r in run['source_originals'].values())
                    + sum(r['bytes'] for r in run['transport_files'].values())
                    + support_total + total + len(raw) + len(auth_raw))
    if static_total > CAPS['static_source_bytes']:
        raise ValueError('INCLUSIVE_STATIC_SOURCE_ENVELOPE')
    return run, {'request_id': REQUEST, 'run': pin(raw), 'authorization': pin(auth_raw),
                 'prerequisites': prerequisites, 'execution_route': 'local_executor',
                 'inclusive_static_source_bytes': static_total,
                 'maximum_scientific_executions': 1, 'actions_activated': False}


def resources(run):
    if (sys.platform != 'linux' or platform.python_version() != '3.12.16'
            or not sys.flags.isolated or not sys.flags.dont_write_bytecode):
        raise ValueError('PYTHON_VERSION_FLAGS')
    executable = Path(sys.executable).resolve(strict=True)
    if str(executable) != run['python_binary']['path']:
        raise ValueError('PYTHON_BINARY_PATH')
    match(bounded_read(executable, 16777216), run['python_binary'])
    match(bounded_read(absolute(run['timeout_binary']['path'])), run['timeout_binary'])
    selected = run['selected_cpu']
    if type(selected) is not int or selected not in os.sched_getaffinity(0):
        raise ValueError('CPU_ADMISSION')
    os.sched_setaffinity(0, {selected})
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    resource.setrlimit(resource.RLIMIT_CPU, (80, 85))
    if (sorted(os.sched_getaffinity(0)) != [selected]
            or resource.getrlimit(resource.RLIMIT_AS) != (536870912, 536870912)
            or resource.getrlimit(resource.RLIMIT_FSIZE) != (2097152, 2097152)):
        raise ValueError('RESOURCE_READBACK')
    return {'python': platform.python_version(), 'executable': str(executable),
            'affinity': [selected], 'rlimit_as': list(resource.getrlimit(resource.RLIMIT_AS)),
            'rlimit_fsize': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'rlimit_cpu': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'aggregate_cgroup_memory_verified': False, 'aggregate_cgroup_memory_bytes': None}


def source_snapshot(run, parse=False):
    root = absolute(run['source_root'])
    wanted = run['source_originals']
    if len(wanted) != 34:
        raise ValueError('SOURCE_ORIGINAL_COUNT')
    actual = []
    for path in root.rglob('*'):
        if path.is_symlink() or path.suffix == '.pyc':
            raise ValueError('SOURCE_LINK_OR_BYTECODE')
        if path.is_file():
            actual.append(path.relative_to(root).as_posix())
    if set(actual) != set(wanted) or len(actual) != len(wanted):
        raise ValueError('EXACT_SOURCE_TREE')
    rows, bodies = {}, {}
    for name, expected in sorted(wanted.items()):
        path = absolute(root / name)
        if not path.is_relative_to(root):
            raise ValueError('SOURCE_PATH_ESCAPE')
        body = bounded_read(path)
        match(body, expected)
        if parse and name.endswith('.py'):
            ast.parse(body, filename=str(path))
        rows[name], bodies[name] = pin(body), body
    freeze_raw = bodies['SOURCE_FREEZE_V1.json']
    if pin(freeze_raw)['sha256'] != FREEZE_SHA:
        raise ValueError('SCIENCE_FREEZE_SHA256')
    freeze = json.loads(freeze_raw)
    if freeze['schema'] != 'hepta.joint-mass-qualification-freeze.v1' or len(freeze['files']) != 26:
        raise ValueError('SCIENCE_FREEZE_CONTRACT')
    if len({r['path'] for r in freeze['files']}) != 26:
        raise ValueError('SCIENCE_FREEZE_DUPLICATE')
    for row in freeze['files']:
        match(bodies[row['path']], row)
    budget = json.loads(bodies['CALL_AND_ARTIFACT_BUDGET_V1.json'])
    if (run['normal_science_paths'] != budget['science_output']['expected_normal_paths']
            or len(set(run['normal_science_paths'])) != 110
            or budget['science_output']['failure_only_paths'] != ['FAILURE.json']):
        raise ValueError('EXACT_SCIENCE_RESULT_NAMES')
    return rows


def transport_snapshot(run, parse=False):
    root = Path(__file__).resolve(strict=True).parent
    if set(run['transport_files']) != ACTIVE or any(root.rglob('*.pyc')):
        raise ValueError('EXACT_TRANSPORT_SET_OR_BYTECODE')
    rows = {}
    for name, expected in sorted(run['transport_files'].items()):
        raw = bounded_read(absolute(root / name))
        match(raw, expected)
        if parse:
            ast.parse(raw, filename=str(root / name))
        rows[name] = pin(raw)
        if name != 'RUN_LOCAL.py':
            module = sys.modules.get(name[:-3])
            if module is None or Path(module.__file__).resolve(strict=True) != root / name:
                raise ValueError('LOADED_TRANSPORT_MODULE_ORIGIN')
    return rows
