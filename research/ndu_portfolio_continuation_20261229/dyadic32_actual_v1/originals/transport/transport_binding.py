"""Pinned portable source, interpreter, route and resource admission; no science imports."""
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

REQUEST = 'ndu-dyadic32-ca8ebade3ce1-v1'
FREEZE_SHA = 'f74e7bb770dad9449aa268675b3bc66315d01eb820b5369344542a745846b46d'
CAPS = {'cpu_affinity': 1, 'as_bytes': 536870912, 'science_file_bytes': 2097152,
        'science_files': 108, 'science_bytes': 41943040,
        'actual_files': 128, 'actual_bytes': 50331648, 'static_bytes': 2097152,
        'worker_with_archives_bytes': 109051904, 'collect_with_platform_logs_bytes': 71303168,
        'archive_file_bytes': 33554432, 'archive_count': 2, 'delivery_bytes': 524288,
        'host_text_bytes': 131072, 'platform_log_reserved_bytes': 16777216,
        'phase_seconds': 180, 'supervisor_deadline_seconds': 230,
        'tree_seconds': 240, 'driver_seconds': 285, 'provider_seconds': 300}
ACTIVE = {'RUN_TASK.py', 'transport_driver.py', 'transport_binding.py', 'science_child.py',
          'result_checks.py', 'archive_io.py', 'actions_io.py', 'completion_supervisor.py'}


def require(value, code):
    if not value:
        raise ValueError(code)


def absolute(value, exists=True):
    path = Path(value)
    require(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents))
            and path.resolve(strict=exists) == path, 'ABSOLUTE_CANONICAL_UNLINKED_PATH')
    return path


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def match(raw, expected):
    require(all(pin(raw)[k] == expected[k] for k in ('bytes', 'sha256')), 'EXACT_BYTES')


def arguments():
    parser = argparse.ArgumentParser()
    for name in ('run', 'run-sha256', 'outer-start-ns'):
        parser.add_argument('--' + name, required=True)
    return parser.parse_args()


def load_binding(args):
    run_path = absolute(args.run)
    raw = bounded_read(run_path, 262144)
    require(pin(raw)['sha256'] == args.run_sha256, 'RUN_SHA256')
    run = json.loads(raw)
    require(run['schema'] == 'hepta.dyadic32.portable-run.v1'
            and run['request_id'] == REQUEST and run['caps'] == CAPS
            and run['execution_route'] == 'hepta_colab_public'
            and run['maximum_scientific_executions'] == 1
            and run['external_data_inputs'] == [] and run['automatic_retries'] == 0,
            'RUN_CONTRACT')
    here = Path(__file__).resolve(strict=True).parent
    root = here.parent
    require(run_path == root / 'RUN_FREEZE_V1.json'
            and Path.cwd().resolve(strict=True) == root, 'RUN_AND_CWD')
    require(run['science_freeze']['sha256'] == FREEZE_SHA, 'ORIGINAL_FREEZE')
    total = len(raw)
    for name, expected in run['prerequisites'].items():
        require('/' not in name and name.endswith('.json'), 'PREREQUISITE_NAME')
        body = bounded_read(absolute(root / 'prerequisites' / name))
        match(body, expected)
        total += len(body)
    total += sum(row['bytes'] for row in run['source_originals'].values())
    total += sum(row['bytes'] for row in run['transport_files'].values())
    total += sum(row['bytes'] for row in run['transport_support_files'].values())
    require(run['static_extra_reserves'] == {'packet_bytes': 1048576,
                                            'public_source_bytes': 262144}, 'STATIC_RESERVES')
    total += sum(run['static_extra_reserves'].values())
    require(total <= CAPS['static_bytes'], 'STATIC_SOURCE_CAP')
    require(type(run['selected_cpu']) is int and run['selected_cpu'] == 0, 'CPU_BINDING')
    return run, root, {'run': pin(raw), 'static_bound_bytes': total,
                       'execution_route': run['execution_route'], 'maximum_scientific_executions': 1}


def resources(run, child=False):
    require(sys.platform == 'linux' and sys.version_info[:2] == (3, 12)
            and sys.flags.isolated and sys.flags.dont_write_bytecode, 'PYTHON_3_12_ISOLATED')
    executable = Path(sys.executable).resolve(strict=True)
    require(str(executable) == run['python_binary']['path'], 'PYTHON_BINARY_PATH')
    match(bounded_read(executable, 16777216), run['python_binary'])
    require(run['selected_cpu'] in os.sched_getaffinity(0), 'CPU_AVAILABLE')
    os.sched_setaffinity(0, {run['selected_cpu']})
    resource.setrlimit(resource.RLIMIT_AS, (CAPS['as_bytes'], CAPS['as_bytes']))
    limit = CAPS['science_file_bytes'] if child else CAPS['archive_file_bytes']
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    resource.setrlimit(resource.RLIMIT_CPU, (280, 285))
    require(list(os.sched_getaffinity(0)) == [run['selected_cpu']]
            and resource.getrlimit(resource.RLIMIT_AS) == (CAPS['as_bytes'],) * 2
            and resource.getrlimit(resource.RLIMIT_FSIZE) == (limit,) * 2, 'RESOURCE_READBACK')
    return {'python': platform.python_version(), 'executable': str(executable),
            'python_binary': run['python_binary'], 'affinity': [run['selected_cpu']],
            'rlimit_as': list(resource.getrlimit(resource.RLIMIT_AS)),
            'rlimit_fsize': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'rlimit_cpu': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'aggregate_cgroup_memory_verified': False, 'aggregate_cgroup_memory_bytes': None}


def source_snapshot(root, run, parse=False):
    source = absolute(root / 'science_source')
    wanted = run['source_originals']
    require(len(wanted) == 67, 'SIXTY_SEVEN_ORIGINAL_FILES')
    found = []
    for path in source.rglob('*'):
        require(not path.is_symlink() and path.suffix != '.pyc', 'SOURCE_LINK_OR_BYTECODE')
        if path.is_file():
            found.append(path.relative_to(source).as_posix())
    require(set(found) == set(wanted) and len(found) == len(wanted), 'SOURCE_TREE_EXACT')
    rows, bodies = {}, {}
    for name, expected in sorted(wanted.items()):
        path = absolute(source / name)
        require(path.is_relative_to(source), 'SOURCE_ESCAPE')
        raw = bounded_read(path)
        match(raw, expected)
        if parse and name.endswith('.py'):
            ast.parse(raw, filename=str(path))
        rows[name], bodies[name] = pin(raw), raw
    match(bodies['SOURCE_FREEZE_V2.json'], run['science_freeze'])
    freeze = json.loads(bodies['SOURCE_FREEZE_V2.json'])
    require(freeze['schema'] == 'hepta.dyadic.qualification-source-freeze.v2'
            and len(freeze['payload']) == 63
            and len({r['relative_path'] for r in freeze['payload']}) == 63,
            'ORIGINAL_SCIENCE_FREEZE_CONTRACT')
    for row in freeze['payload']:
        match(bodies[row['relative_path']], row)
    budget = json.loads(bodies['OUTPUT_LIMITS_V2.json'])
    caps = {row['path']: row['maximum_bytes'] for row in budget['file_caps']}
    require(budget['normal_files'] == 104 and budget['allowed_files'] == 108
            and budget['total_science_bytes_cap'] == 41943040
            and budget['sum_of_all_file_caps'] == sum(caps.values()) == 35192814
            and budget['normal_names'] == run['normal_science_paths']
            and caps == run['science_file_caps']
            and set(caps) == set(run['normal_science_paths'] + run['failure_science_paths']),
            'FIXED_OUTPUT_BUDGET')
    work = json.loads(bodies['FIXED_WORK_AND_INPUTS_V2.json'])
    require(work['planned']['candidate_calls'] == 24
            and work['planned']['original_validate_calls_after_seal'] == 8
            and work['planned']['original_work_finish_calls'] == 8
            and work['planned']['directional_moments_calls'] == 0
            and work['upper_bounds']['all_interface_attempts_including_first_over_limit'] == 1605664
            and work['upper_bounds']['phase_seconds'] == CAPS['phase_seconds']
            and work['upper_bounds']['proposed_tree_seconds'] == CAPS['tree_seconds']
            and work['upper_bounds']['proposed_outer_seconds'] == CAPS['provider_seconds'],
            'FIXED_WORK_AND_TIME_BUDGET')
    return rows


def transport_snapshot(root, run, parse=False):
    require(set(run['transport_files']) == ACTIVE, 'TRANSPORT_EXACT_SET')
    rows = {}
    combined = dict(run['transport_files'])
    require(not set(combined).intersection(run['transport_support_files']), 'SUPPORT_DISTINCT')
    combined.update(run['transport_support_files'])
    for name, expected in sorted(combined.items()):
        require('/' not in name and name.isascii(), 'TRANSPORT_NAME')
        raw = bounded_read(absolute(root / 'transport' / name))
        match(raw, expected)
        if parse and name.endswith('.py'):
            ast.parse(raw, filename=str(root / 'transport' / name))
        rows[name] = pin(raw)
    require(not any(root.rglob('*.pyc')), 'NO_BYTECODE')
    return rows


def science_argv(root, run):
    values = {'PYTHON': run['python_binary']['path'], 'SOURCE': str(root / 'science_source'),
              'OUTPUT': str(root / 'actual' / 'science')}
    return [part.format(**values) for part in run['science_argv_template']]
