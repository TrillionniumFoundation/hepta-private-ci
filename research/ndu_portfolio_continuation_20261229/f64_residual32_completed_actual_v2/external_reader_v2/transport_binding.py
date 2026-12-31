"""Pinned portable source, interpreter, route and resource admission; no science imports."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys

from actions_io import bounded_read

from transport_limits import (ACTIVE, CAPS, FREEZE_SHA, PYTHON, REQUEST, SUPERVISOR,
                              declared_science)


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
    require(run['schema'] == 'hepta.f64-residual32.portable-run.v1'
            and run['request_id'] == REQUEST and run['caps'] == CAPS
            and run['execution_route'] == 'hepta_rog_bounded'
            and run['maximum_scientific_executions'] == 1
            and run['external_data_inputs'] == [] and run['automatic_retries'] == 0,
            'RUN_CONTRACT')
    here = Path(__file__).resolve(strict=True).parent
    root = here.parent
    require(run_path == root / 'RUN_FREEZE_V1.json'
            and Path.cwd().resolve(strict=True) == root, 'RUN_AND_CWD')
    require(run['science_freeze']['sha256'] == FREEZE_SHA, 'ORIGINAL_FREEZE')
    require(run['python_binary'] == PYTHON, 'HISTORICALLY_PINNED_PYTHON')
    require(set(run['prerequisites']) == {
        'ROOT_COMBINED_SOURCE_GATE_V1.json', 'ROOT_QUALIFICATION_METADATA_V1.json',
        'GENERAL_READER_REVIEW_V1.json', 'GENERAL_READER_METADATA_V1.json',
        'TRAINABLE42_ENVIRONMENT.json', 'TRANSPORT_SOURCE_FREEZE_V1.json'}, 'PREREQUISITE_SET')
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
    static_count = (1 + len(run['prerequisites']) + len(run['source_originals'])
                    + len(run['transport_files']) + len(run['transport_support_files']) + 2)
    require(total <= CAPS['static_bytes'] and static_count <= CAPS['static_files'],
            'STATIC_SOURCE_CAP')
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
    require(len(wanted) == 57, 'FIFTY_SEVEN_ORIGINAL_FILES')
    found, entries = [], 0
    for path in source.rglob('*'):
        entries += 1
        require(entries <= 512, 'SOURCE_ENTRY_CAP')
        require((stat.S_ISREG(path.lstat().st_mode) or stat.S_ISDIR(path.lstat().st_mode))
                and path.suffix != '.pyc', 'SOURCE_LINK_SPECIAL_OR_BYTECODE')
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
    match(bodies['SOURCE_FREEZE_V1.json'], run['science_freeze'])
    freeze = json.loads(bodies['SOURCE_FREEZE_V1.json'])
    require(freeze['schema'] == 'hepta.f64-residual-qualification.source-freeze.v1'
            and len(freeze['payload']) == 54
            and len({r['relative_path'] for r in freeze['payload']}) == 54,
            'ORIGINAL_SCIENCE_FREEZE_CONTRACT')
    for row in freeze['payload']:
        match(bodies[row['relative_path']], row)
    budget = json.loads(bodies['ARTIFACT_CONTRACT_V1.json'])
    caps, normal = declared_science()
    require(budget['schema'] == 'hepta.f64-residual-qualification.artifacts.v1'
            and budget['normal_files'] == 153 and budget['allowed_names'] == 274
            and budget['per_process_file_size_bytes'] == CAPS['science_file_bytes']
            and budget['science_inclusive_bytes_limit'] == CAPS['science_bytes']
            and len(budget['files']) == len(caps)
            and {r['path']: r['maximum_bytes'] for r in budget['files']} == caps
            and sorted(r['path'] for r in budget['files'] if r['normal']) == normal
            and run['normal_science_paths'] == normal and run['science_file_caps'] == caps
            and run['failure_science_paths'] == sorted(set(caps) - set(normal)),
            'FIXED_OUTPUT_BUDGET')
    work = json.loads(bodies['RUN_REQUIREMENTS_V1.json'])
    require(work['fixed_calls'] == {
        'fixture_factories': 2, 'typed_input_snapshots_normal': 96, 'candidate': 32,
        'positive_returns_expected': 10, 'expected_refusals': 22,
        'postseal_blueprints': 32, 'postseal_positive_wire_reads': 10,
        'extra_root': 0, 'reader_kernel': 0, 'reader_sqrt_log': 0, 'native': 0, 'neural': 0}
        and work['fixed_work_bounds'] == {'candidate_attempts_including_first_over': 131104,
             'reader_operations': 40000, 'reader_first_over_attempt': 40001,
             'reader_integer_bits': 4194304}
        and work['science']['phase_seconds'] == CAPS['phase_seconds']
        and work['tree']['maximum_seconds'] == CAPS['tree_seconds']
        and work['outer']['maximum_seconds'] == CAPS['provider_seconds'], 'FIXED_WORK_AND_TIME_BUDGET')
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
    require(rows['completion_supervisor.py'] == SUPERVISOR, 'UNCHANGED_SUPERVISOR')
    entries = list((root / 'transport').iterdir())
    require(len(entries) <= 28 and all(stat.S_ISREG(p.lstat().st_mode) for p in entries),
            'TRANSPORT_REGULAR_FILES_ONLY')
    observed = {p.name for p in entries}
    require(observed == set(combined) and not any(root.rglob('*.pyc')), 'TRANSPORT_EXACT_TREE_NO_BYTECODE')
    return rows


def science_argv(root, run):
    values = {'PYTHON': run['python_binary']['path'], 'SOURCE': str(root / 'science_source'),
              'OUTPUT': str(root / 'actual' / 'science')}
    return [part.format(**values) for part in run['science_argv_template']]
