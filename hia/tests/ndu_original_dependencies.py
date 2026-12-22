#!/usr/bin/env python3
"""Build the original SHA2-only dependency graph once in a new private directory.

Only two offline Cargo commands are permitted. This stage executes no NDU
oracle, native library, consumer, formatter, downloader or version-probe CLI.
"""

import argparse
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile
import time
import tomllib
import traceback

import ndu_original_archive_inputs as archives
import ndu_original_runtime as runtime


ROOT_PACKAGE = 'hepta-ndu-original-dependencies'
ROOT_CRATE = 'hepta_ndu_original_dependencies'
REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'
SCHEMA = 'codex.hia.ndu-original-dependencies.v1'


def configuration_observations(project, inherited_home, private_home):
    """Record actual candidates; an ancestor configuration is never assumed absent."""
    candidates = {}
    for directory in (project, *project.parents):
        for name in ('config', 'config.toml'):
            path = directory / '.cargo' / name
            candidates[str(path)] = 'private-project' if directory == project else 'cwd-ancestor'
    for root, group in ((inherited_home, 'inherited-cache-home-unused-by-child'),
                        (private_home, 'private-Cargo-home')):
        for name in ('config', 'config.toml'):
            candidates[str(root / name)] = group
    rows = []
    for spelling, group in sorted(candidates.items()):
        path = Path(spelling)
        if os.path.lexists(path):
            info = runtime.identity(path)
            runtime.require(group == 'private-project' and path.name == 'config.toml'
                            or group == 'inherited-cache-home-unused-by-child',
                            'unexpected applicable Cargo configuration')
            rows.append({'group': group, 'state': 'regular', **info})
        else:
            rows.append({'group': group, 'state': 'absent', 'path': spelling})
    return rows


def admit_inherited_environment(environment):
    # Reject routing/profile overrides instead of deleting or changing them.
    forbidden = {
        'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS',
        'CARGO_BUILD_RUSTC', 'CARGO_BUILD_RUSTC_WRAPPER', 'CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER',
        'CARGO_BUILD_TARGET', 'CARGO_BUILD_TARGET_DIR', 'CARGO_TARGET_DIR',
        'CARGO_BUILD_RUSTFLAGS', 'CARGO_BUILD_RUSTDOCFLAGS', 'RUSTC_BOOTSTRAP',
        'LD_PRELOAD', 'LD_LIBRARY_PATH',
    }
    bad = sorted(name for name in environment if name in forbidden
                 or name.startswith(('CARGO_PROFILE_', 'CARGO_TARGET_', 'CARGO_SOURCE_')))
    runtime.require(not bad, 'inherited compiler/configuration override requires separate admission: '
                    + ', '.join(bad))
    return runtime.environment_identity(environment)


def prepare_dependency_data(output, cache, admitted):
    fixture = runtime.FIXTURE
    metadata = {row['stored']: row for row in admitted['manifests']['dependency-source-manifest.json']['files']}
    authority = output / 'authority'
    authority.mkdir(mode=0o700)
    for stored in metadata:
        if stored.startswith('dependency-authority/upstream/'):
            relative = stored.removeprefix('dependency-authority/').removesuffix('.txt')
            destination = authority / relative
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            _, raw = runtime.check_identity(admitted['files'][str(fixture / stored)], collect=True)
            runtime.write_bytes(destination, raw)
    _, expected_raw = runtime.check_identity(
        admitted['files'][str(fixture / 'dependency-authority/archive-expectations.json')], collect=True)
    expected = json.loads(expected_raw)
    paths = {row['name']: cache / (row['name'] + '-' + row['version'] + '.crate')
             for row in expected['packages']}
    archive_before = {name: runtime.identity(path) for name, path in paths.items()}
    archive_admission = archives.admit_archive_manifests(expected, paths, authority)
    vendor = output / 'vendor'
    vendor.mkdir(mode=0o700)
    sources, generated = [], []
    for package in expected['packages']:
        prefix = package['name'] + '-' + package['version']
        _, raw = runtime.check_identity(archive_before[package['name']], collect=True)
        runtime.require({'bytes': len(raw), 'sha256': runtime.digest(raw)} == package['archive'],
                        'original archive bytes differ')
        seen, files, count, extent = set(), {}, 0, 0
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
            for member in archive:
                spelling = member.name.rstrip('/') if member.isdir() else member.name
                path = runtime.safe_relative(spelling)
                runtime.require(path.parts[0] == prefix and spelling not in seen
                                and (member.isdir() or member.isfile()), 'unsafe source archive member')
                seen.add(spelling)
                destination = vendor / path
                if member.isdir():
                    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
                    continue
                runtime.require(len(path.parts) >= 2 and member.size >= 0, 'invalid archived source file')
                count += 1
                extent += member.size
                runtime.require(count <= package['source_files'] and extent <= package['source_bytes'],
                                'archive exceeds its original file/byte inventory')
                relative = PurePosixPath(*path.parts[1:]).as_posix()
                runtime.require(relative != '.cargo-checksum.json', 'archive substitutes generated metadata')
                stream = archive.extractfile(member)
                runtime.require(stream is not None, 'missing original archive member')
                with stream:
                    body = stream.read(member.size + 1)
                runtime.require(len(body) == member.size, 'incomplete original archive member')
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                row = runtime.write_bytes(destination, body)
                sources.append(row)
                files[relative] = row['sha256']
        runtime.require((count, extent) == (package['source_files'], package['source_bytes']),
                        'complete original archive inventory differs')
        metadata_row = runtime.write_json(vendor / prefix / '.cargo-checksum.json',
                                          {'files': files, 'package': package['original_lock_checksum']})
        generated.append(metadata_row)
    runtime.require(len(sources) == 516 and sum(row['bytes'] for row in sources) == 6067412
                    and len(generated) == 10, 'complete private vendor inventory differs')
    project = output / 'project'
    (project / 'src').mkdir(mode=0o700, parents=True)
    (project / '.cargo').mkdir(mode=0o700)
    for stored, name in (('dependency-project/Cargo.toml.txt', 'Cargo.toml'),
                         ('dependency-project/lib.rs.txt', 'src/lib.rs')):
        _, raw = runtime.check_identity(admitted['files'][str(fixture / stored)], collect=True)
        runtime.write_bytes(project / name, raw)
    _, config_template = runtime.check_identity(
        admitted['files'][str(fixture / 'dependency-project/config.toml.txt')], collect=True)
    sentinel = b'"UNBOUND_ACTUAL_NDU_VENDOR_DIRECTORY"'
    runtime.require(config_template.count(sentinel) == 1, 'original Cargo config sentinel differs')
    config = config_template.replace(sentinel, json.dumps(str(vendor)).encode())
    runtime.write_bytes(project / '.cargo/config.toml', config)
    (output / 'cargo-home').mkdir(mode=0o700)
    return {'archives': archive_before, 'archive_admission': archive_admission,
            'vendor': runtime.snapshot(vendor), 'authority': runtime.snapshot(authority),
            'project': runtime.snapshot(project), 'private_home': runtime.snapshot(output / 'cargo-home')}


def validate_lock(project, expected):
    info, raw = runtime.identity(project / 'Cargo.lock', maximum=1024 * 1024, collect=True)
    lock = tomllib.loads(raw.decode())
    runtime.require(lock.get('version') == 4 and type(lock.get('package')) is list
                    and len(lock['package']) == 11, 'generated lock scope differs')
    actual = {row['name']: row for row in lock['package']}
    runtime.require(len(actual) == 11 and set(actual) == set(expected), 'lock has missing/duplicate packages')
    for name, requirement in expected.items():
        row = actual[name]
        allowed = {'name', 'version', 'dependencies'} if name == ROOT_PACKAGE else {
            'name', 'version', 'dependencies', 'source', 'checksum'}
        runtime.require(set(row) <= allowed and row['version'] == requirement['version']
                        and sorted(row.get('dependencies', [])) == requirement['dependencies'],
                        'generated lock version or dependency edge differs')
        if name != ROOT_PACKAGE:
            runtime.require(row.get('source') == REGISTRY and row.get('checksum') == requirement['checksum'],
                            'generated lock changed original registry identity')
    return {'identity': info, 'packages': lock['package']}


def cargo_events(path, output, expected):
    project, target = output / 'project', output / 'target'
    artifact_rows, scripts, warnings, finished, count = {}, {}, [], 0, 0
    packages = expected['expected_lock']
    identities = {REGISTRY + '#' + name + '@' + row['version']: name
                  for name, row in packages.items() if name != ROOT_PACKAGE}
    identities.update({'path+file://' + str(project) + '#' + ROOT_PACKAGE + '@0.0.0': ROOT_PACKAGE,
                       'path+file://' + str(project) + '#0.0.0': ROOT_PACKAGE})
    with path.open('rb') as stream:
        for line in stream:
            count += 1
            runtime.require(count <= 10000 and len(line) <= 1024 * 1024, 'Cargo JSON extent differs')
            event = json.loads(line)
            reason = event.get('reason')
            if reason == 'build-finished':
                runtime.require(event.get('success') is True, 'Cargo did not report success')
                finished += 1
                continue
            runtime.require(finished == 0 and event.get('package_id') in identities,
                            'unexpected Cargo package/event order')
            name = identities[event['package_id']]
            if reason == 'compiler-message':
                warnings.append({'package': name, 'line': count, 'bytes': len(line),
                                 'sha256': runtime.digest(line)})
                continue
            if reason == 'build-script-executed':
                runtime.require(name in expected['build_script_packages'] and name not in scripts,
                                'unexpected build-script event')
                directory = Path(event['out_dir'])
                runtime.require(directory.parent.parent == target / runtime.TARGET / 'debug/build'
                                and directory.name == 'out' and directory.parent.name.startswith(name + '-')
                                and event.get('linked_libs') == [] and event.get('linked_paths') == []
                                and event.get('env') == [], 'build script changed link/output routing')
                files = {filename: runtime.identity(directory.parent / filename)
                         for filename in ('output', 'stderr', 'root-output')
                         if (directory.parent / filename).exists()}
                runtime.require('output' in files, 'missing actual build-script stdout')
                scripts[name] = {'event': event, 'files': files}
                continue
            runtime.require(reason == 'compiler-artifact', 'unreviewed Cargo event kind')
            cargo_target = event['target']
            role = 'build-script' if cargo_target['kind'] == ['custom-build'] else 'library'
            runtime.require(role == 'build-script' or cargo_target['kind'] == ['lib'], 'unexpected Cargo target kind')
            key = name + ':' + role
            runtime.require(key not in artifact_rows and event.get('fresh') is False,
                            'duplicate or reused dependency artifact')
            if name == ROOT_PACKAGE:
                source, features = project / 'src/lib.rs', []
            else:
                runtime.require(name in expected['expected_features'], 'inactive target package was compiled')
                package = output / 'vendor' / (name + '-' + packages[name]['version'])
                source = package / ('build.rs' if role == 'build-script' else expected['library_paths'][name])
                features = expected['expected_features'][name]
            runtime.require(Path(cargo_target['src_path']) == source and sorted(event['features']) == features
                            and event['profile'].get('test') is False, 'compiled source/features/profile differ')
            if role == 'build-script':
                runtime.require(name in expected['build_script_packages'], 'inactive build script was compiled')
                artifact_root = target / 'debug/build'
            elif name in expected['host_only_library_packages']:
                artifact_root = target / 'debug/deps'
            else:
                artifact_root = target / runtime.TARGET / 'debug/deps'
            files = []
            for filename in event['filenames']:
                candidate = Path(filename)
                if name == ROOT_PACKAGE:
                    exported = target / runtime.TARGET / 'debug' / ('lib' + ROOT_CRATE + '.rlib')
                    metadata = candidate.parent == artifact_root and candidate.name.startswith('lib' + ROOT_CRATE + '-') and candidate.suffix == '.rmeta'
                    runtime.require(candidate == exported or metadata, 'root artifact export differs')
                else:
                    runtime.require(candidate.is_relative_to(artifact_root), 'artifact escaped its target/host context')
                row, body = runtime.identity(candidate, collect=True)
                if candidate.suffix == '.rlib':
                    runtime.require(body.startswith(b'!<arch>\n'), 'dependency is not an actual rlib archive')
                files.append(row)
            runtime.require(files, 'Cargo artifact has no actual files')
            if role == 'library':
                runtime.require(sum(Path(row['path']).suffix == '.rlib' for row in files) == 1,
                                'library requires exactly one actual rlib')
            else:
                runtime.require(any(os.access(row['path'], os.X_OK) for row in files), 'build script executable absent')
            artifact_rows[key] = {'event': event, 'files': files,
                                  'context': 'host' if role == 'build-script' or name in expected['host_only_library_packages'] else 'target'}
    keys = {name + ':library' for name in (*expected['expected_features'], ROOT_PACKAGE)}
    keys |= {name + ':build-script' for name in expected['build_script_packages']}
    runtime.require(set(artifact_rows) == keys and set(scripts) == set(expected['build_script_packages'])
                    and finished == 1, 'actual Linux feature/build closure is incomplete')
    return {'artifacts': artifact_rows, 'build_scripts': scripts, 'warnings': warnings,
            'event_count': count, 'build_finished_success': True}


def commands(cargo, output):
    project = output / 'project'
    return [[str(cargo), 'generate-lockfile', '--offline', '--manifest-path', str(project / 'Cargo.toml')],
            [str(cargo), 'build', '--frozen', '--offline', '--lib', '--jobs', '1',
             '--target', runtime.TARGET, '--manifest-path', str(project / 'Cargo.toml'),
             '--target-dir', str(output / 'target'), '--message-format=json-render-diagnostics']]


def run(args):
    began = time.monotonic()
    output = args.output.absolute()
    runtime.require(output.name == 'ndu-original-dependencies' and not output.is_relative_to(runtime.ROOT),
                    'dependency writer requires its new private output owner')
    runtime.no_link_parents(output)
    output.mkdir(mode=0o700, exist_ok=False)
    logs = output / 'logs'
    logs.mkdir(mode=0o700)
    report = args.report.absolute()
    runtime.require(not report.exists(), 'new dependency report required')
    environment = os.environ.copy()
    limits = runtime.resource_snapshot()
    result = {'schema': SCHEMA, 'passed': False, 'status': 'failed', 'checks': 0,
              'output_root': str(output), 'target': runtime.TARGET, 'commands': [],
              'Cargo_commands': 0, 'original_Rust_processes': 0, 'native_calls': 0,
              'consumer_calls': 0, 'automatic_retries': 0, 'http_GETs': 0,
              'historical_success_transferred': False, 'whole_product_qualified': False,
              'SDK_linker_loader_and_Python_runtime_fully_qualified': False,
              'limits': {'commands': 2, 'each_wall_seconds': 60, 'each_CPU_seconds': 60,
                         'each_output_bytes': runtime.FSIZE_CAP, 'child_deadline_seconds': 120,
                         'outer_wall_seconds_required': 130, 'jobs': 1, 'SIGKILL_reap_seconds': 5}}
    before, tools_before, config_before = None, None, None
    try:
        result['producer_sources_before'] = {
            name: runtime.identity(runtime.ROOT / name) for name in (
                'hia/tests/ndu_original_runtime.py', 'hia/tests/ndu_original_archive_inputs.py',
                'hia/tests/ndu_original_dependencies.py')}
        result['environment_before'] = admit_inherited_environment(environment)
        result['candidate'] = runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
        result['existing_rustc_observation'] = runtime.admit_prior_rustc_observation(
            json.loads(args.rustc_observation), args.rustc)
        admitted = runtime.fixture_inputs()
        result['fixture_before'] = admitted
        tools_before = runtime.tool_snapshot(args.rustc, include_cargo=True)
        result['toolchain_before'] = tools_before
        cache = args.archive_cache.resolve(strict=True)
        runtime.require(stat.S_ISDIR(cache.lstat().st_mode), 'fixed archive cache directory required')
        before = prepare_dependency_data(output, cache, admitted)
        result['data_before'] = before
        inherited_home = Path(environment.get('CARGO_HOME', str(Path.home() / '.cargo'))).absolute()
        config_before = configuration_observations(output / 'project', inherited_home, output / 'cargo-home')
        result['configurations_before'] = config_before
        expected = json.loads((runtime.FIXTURE / 'dependency-authority/build-expectations.json').read_bytes())
        runtime.require(expected['schema'] == 'codex.hia.ndu-linux-dependency-expectations.v1'
                        and expected['target'] == expected['host'] == runtime.TARGET,
                        'Linux dependency expectation differs')
        child = environment.copy()
        child.update(CARGO_HOME=str(output / 'cargo-home'), RUSTC=tools_before['tools']['rustc']['path'])
        result['child_environment_changes'] = {'CARGO_HOME': str(output / 'cargo-home'),
                                               'RUSTC': tools_before['tools']['rustc']['path']}
        argv = commands(tools_before['tools']['cargo']['path'], output)
        runtime.run_command(argv[0], '01-generate-lockfile', cwd=output / 'project', environment=child,
                            logs=logs, stdin_path=None, started=began, deadline=120, commands=result['commands'])
        result['lock'] = validate_lock(output / 'project', expected['expected_lock'])
        stdout = runtime.run_command(argv[1], '02-build', cwd=output / 'project', environment=child,
                                     logs=logs, stdin_path=None, started=began, deadline=120, commands=result['commands'])
        result['actual_compile_graph'] = cargo_events(stdout, output, expected)
        result['lock_after'] = validate_lock(output / 'project', expected['expected_lock'])
        runtime.require(result['lock'] == result['lock_after'], 'generated lock changed during frozen build')
        sha2 = result['actual_compile_graph']['artifacts']['sha2:library']['files']
        result['actual_sha2_rlib'] = next(row for row in sha2 if Path(row['path']).suffix == '.rlib')
        result['target_snapshot'] = runtime.snapshot(output / 'target')
        result['private_Cargo_home_snapshot'] = runtime.snapshot(output / 'cargo-home')
        result['passed'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        result['Cargo_commands'] = sum(row['started'] for row in result['commands'])
        errors = []
        try:
            result['producer_sources_after'] = {
                name: runtime.identity(runtime.ROOT / name) for name in result.get('producer_sources_before', {})}
            runtime.require(result.get('producer_sources_before') == result['producer_sources_after'],
                            'dependency producer source changed')
            result['fixture_after'] = runtime.fixture_inputs()
            runtime.require(result.get('fixture_before') == result['fixture_after'], 'frozen fixture inputs changed')
            if tools_before is not None:
                result['toolchain_after'] = runtime.tool_snapshot(args.rustc, include_cargo=True)
                runtime.require(result['toolchain_after'] == tools_before, 'Rust/toolchain inputs changed')
            if before is not None:
                after = {name: runtime.snapshot(output / name) for name in ('vendor', 'authority')}
                after['archives'] = {name: runtime.check_identity(row) for name, row in before['archives'].items()}
                result['data_after'] = after
                runtime.require(after['vendor'] == before['vendor'] and after['authority'] == before['authority']
                                and after['archives'] == before['archives'], 'source/archive data changed')
                for row in before['project']['files'].values():
                    runtime.require(runtime.check_identity(row) == row, 'dependency project/config changed')
                runtime.require(set(runtime.directory_files(output / 'project')['files'])
                                <= set(before['project']['files']) | {'Cargo.lock'}, 'project file set changed')
            if config_before is not None:
                result['configurations_after'] = configuration_observations(output / 'project', inherited_home,
                                                                            output / 'cargo-home')
                runtime.require(result['configurations_after'] == config_before, 'Cargo configuration candidates changed')
            result['environment_after'] = runtime.environment_identity(os.environ)
            if 'candidate' in result:
                runtime.require(runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
                                == result['candidate'], 'current candidate identity changed')
            runtime.require(result['environment_after'] == result.get('environment_before')
                            and runtime.resource_snapshot() == limits, 'parent environment/resources changed')
        except BaseException:
            errors.append(traceback.format_exc())
        result['postflight_errors'] = errors
        result['inputs_unchanged'] = not errors
        result['passed'] = result['passed'] and not errors and result['Cargo_commands'] == 2
        result['status'] = 'passed' if result['passed'] else 'failed'
        result['checks'] = 5 if result['passed'] else 0
        result['elapsed_seconds'] = time.monotonic() - began
        runtime.write_json(report, result)
    print(json.dumps({'schema': SCHEMA, 'status': result['status'], 'report': str(report)}), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--rustc-observation', required=True)
    parser.add_argument('--archive-cache', type=Path, required=True)
    parser.add_argument('--candidate-identity', type=Path, required=True)
    parser.add_argument('--candidate-identity-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    arguments = parser.parse_args()
    runtime.install_cancellation()
    raise SystemExit(run(arguments))
