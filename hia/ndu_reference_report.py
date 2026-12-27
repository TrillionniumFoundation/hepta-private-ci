"""Read retained NDU original-reference evidence without starting any process.

Live gates additionally check actual source/compiler/dependency files. CI replay
rebases only retained private artifact paths. Neither mode qualifies native.
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tests'))
import ndu_original_runtime as runtime
import ndu_original_evidence as evidence
import ndu_aggregation_sequence_reader as sequences


DEPENDENCY_SCHEMA = 'codex.hia.ndu-original-dependencies.v1'
REFERENCE_SCHEMA = 'codex.hia.ndu-original-reference.v1'
MODES = ('aggregation', 'preference', 'aggregation-sequence')
HELPERS = (
    'hia/tests/ndu_original_runtime.py',
    'hia/tests/ndu_original_archive_inputs.py',
    'hia/tests/ndu_original_dependencies.py',
    'hia/tests/ndu_original_reference.py',
    'hia/tests/ndu_original_inputs.py',
    'hia/tests/ndu_aggregation_sequence_reader.py',
    'hia/ndu_original_evidence.py',
    'hia/ndu_reference_report.py',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_helpers():
    return {name: runtime.identity(runtime.ROOT / name) for name in HELPERS}


def check_current_fixture(recorded):
    current = runtime.fixture_inputs()
    require(recorded['manifests'] == current['manifests'] and recorded['tree'] == current['tree'],
            'reference fixture differs from current fixed source')
    marker = '/hia/tests/fixtures/ndu_original_reference/'
    old = {}
    for path, row in recorded['files'].items():
        require(path.count(marker) == 1 and row['path'] == path, 'fixture path binding differs')
        relative = path.split(marker, 1)[1]
        runtime.safe_relative(relative)
        require(relative not in old, 'duplicate fixture identity')
        old[relative] = row
    now = {str(Path(path).relative_to(runtime.FIXTURE)): row for path, row in current['files'].items()}
    require(set(old) == set(now) and all(info_equal(old[name], now[name]) for name in old),
            'reference frozen fixture file bytes differ')
    return current


def info_equal(first, second):
    return all(first.get(key) == second.get(key) for key in ('bytes', 'sha256'))


def read_json(path, *, maximum=8 * 1024 * 1024):
    info, raw = runtime.identity(path, maximum=maximum, collect=True)
    return info, json.loads(raw)


def admit_candidate(candidate, *, artifact_root=None, live=True):
    require(type(candidate) is dict and set(candidate) == {'record', 'value'},
            'missing complete current candidate binding')
    original = Path(candidate['record']['path'])
    require(original.name == 'ndu-original-candidate.json' and original.parent.name == 'reports',
            'candidate record is not owned by this CI run')
    actual = original if live else Path(artifact_root) / 'reports/ndu-original-candidate.json'
    current = runtime.candidate_record(actual, candidate['record']['sha256'])
    require(info_equal(current['record'], candidate['record']) and current['value'] == candidate['value'],
            'current candidate identity changed')
    if live:
        require(current == candidate, 'live candidate identity/stat changed')
    else:
        _, summary = read_json(Path(artifact_root) / 'summary.json', maximum=16 * 1024 * 1024)
        require(summary.get('input_identity') == candidate['value'],
                'retained original evidence belongs to a different CI candidate')
    return current


def local_file(row, original_root, actual_root, *, collect=False):
    path = Path(row['path'])
    original_root, actual_root = Path(original_root), Path(actual_root)
    require(path.is_absolute() and path.is_relative_to(original_root), 'retained artifact escapes its owner')
    relative = path.relative_to(original_root)
    runtime.safe_relative(str(relative))
    value = runtime.identity(actual_root / relative, maximum=max(row['bytes'], 1), collect=collect)
    observed = value[0] if collect else value
    require(info_equal(row, observed), 'retained artifact bytes changed')
    return value


def check_snapshot(snapshot, original_root, actual_root):
    tree = runtime.directory_files(actual_root)
    require(tree == snapshot['tree'] and sorted(snapshot['files']) == tree['files'],
            'retained artifact file/directory set changed')
    for relative, row in snapshot['files'].items():
        require(Path(row['path']) == Path(original_root) / relative, 'snapshot member path differs')
        local_file(row, original_root, actual_root)


def check_commands(rows, expected, output, actual_output, *, cwd, stdin_rows=None):
    require(type(rows) is list and len(rows) == len(expected), 'actual command count differs')
    seen = set()
    for index, (row, argv) in enumerate(zip(rows, expected, strict=True)):
        require(type(row) is dict and row['name'] not in seen, 'duplicate command record')
        seen.add(row['name'])
        require(row['argv'] == argv and row['cwd'] == str(cwd), 'command argument/cwd binding differs')
        require(row.get('started') is True and type(row.get('returncode')) is int and row['returncode'] == 0
                and row.get('timeout') is False and row.get('automatic_retry') is False
                and row.get('own_session_and_process_group') is True
                and row.get('process_group_absent_at_return') is True
                and row.get('parent_limits_unchanged') is True, 'command execution contract differs')
        require(type(row.get('wall_timeout_seconds')) in (int, float)
                and 0 < row['wall_timeout_seconds'] <= 60
                and row.get('post_SIGKILL_reap_seconds_maximum') == 5,
                'command wall/reap budget changed')
        inherited = row['inherited_resource_limits']
        require(set(inherited) == set(runtime.RESOURCE_NAMES), 'inherited resource scope differs')
        for name, maximum in (('RLIMIT_CPU', 60), ('RLIMIT_FSIZE', runtime.FSIZE_CAP)):
            require(row['child_limits_requested'][name] == runtime.capped_pair(inherited[name], maximum),
                    'child resource limit widened or changed')
        require(set(row['child_limits_requested']) == {'RLIMIT_CPU', 'RLIMIT_FSIZE'},
                'unexpected child resource alteration')
        require(not any(row.get(name) for name in ('group_killed_on_timeout', 'group_killed_on_exception',
                                                  'lingering_descendants_killed')), 'child descendants required cleanup')
        require(all(type(row.get(name)) is int and row[name] == 0
                    for name in ('group_kill_attempts', 'reap_attempts'))
                and all(name in row and row[name] is None
                        for name in ('primary_error', 'cleanup_error', 'reap_error'))
                and row.get('postcheck_errors') == []
                and 'lingering_descendants_observed' not in row,
                'original command required failure cleanup or has a retained error')
        for stream in ('stdout', 'stderr'):
            require(row[stream]['bytes'] <= runtime.FSIZE_CAP, 'command stream exceeds its fixed budget')
            local_file(row[stream], output, actual_output)
        if stdin_rows is None or stdin_rows[index] is None:
            require('stdin' not in row, 'unexpected command stdin')
        else:
            require(row.get('stdin') == stdin_rows[index], 'original process read a different input stream')


def dependency_commands(cargo, output):
    project = Path(output) / 'project'
    return [[cargo, 'generate-lockfile', '--offline', '--manifest-path', str(project / 'Cargo.toml')],
            [cargo, 'build', '--frozen', '--offline', '--lib', '--jobs', '1',
             '--target', runtime.TARGET, '--manifest-path', str(project / 'Cargo.toml'),
             '--target-dir', str(Path(output) / 'target'), '--message-format=json-render-diagnostics']]


def admit_dependencies(report_path, *, actual_output=None, live=True):
    report_info, report = read_json(report_path)
    require(report.get('schema') == DEPENDENCY_SCHEMA and report.get('status') == 'passed'
            and report.get('passed') is True and report.get('checks') == 5
            and report.get('target') == runtime.TARGET and report.get('Cargo_commands') == 2,
            'shared original dependencies have no current Linux success')
    for key in ('original_Rust_processes', 'native_calls', 'consumer_calls', 'automatic_retries', 'http_GETs'):
        require(type(report.get(key)) is int and report[key] == 0, 'dependency stage scope differs: ' + key)
    require(report.get('historical_success_transferred') is False
            and report.get('whole_product_qualified') is False
            and report.get('inputs_unchanged') is True and report.get('postflight_errors') == [],
            'dependency input preservation or admission scope differs')
    require(report['limits'] == {'commands': 2, 'each_wall_seconds': 60, 'each_CPU_seconds': 60,
                                'each_output_bytes': runtime.FSIZE_CAP, 'child_deadline_seconds': 120,
                                'outer_wall_seconds_required': 130, 'jobs': 1, 'SIGKILL_reap_seconds': 5},
            'dependency budget changed')
    output = Path(report['output_root'])
    actual_output = Path(actual_output) if actual_output is not None else output
    require(output.name == actual_output.name == 'ndu-original-dependencies', 'dependency output owner differs')
    admit_candidate(report['candidate'], artifact_root=actual_output.parent, live=live)
    require(report['fixture_before'] == report['fixture_after']
            and report['toolchain_before'] == report['toolchain_after']
            and report['configurations_before'] == report['configurations_after']
            and report['environment_before'] == report['environment_after'], 'dependency before/after records differ')
    check_current_fixture(report['fixture_before'])
    producers = ('hia/tests/ndu_original_runtime.py', 'hia/tests/ndu_original_archive_inputs.py',
                 'hia/tests/ndu_original_dependencies.py')
    require(report['producer_sources_before'] == report['producer_sources_after']
            and set(report['producer_sources_before']) == set(producers), 'dependency producer source scope differs')
    for name in producers:
        require(info_equal(report['producer_sources_before'][name], runtime.identity(runtime.ROOT / name)),
                'dependency producer source differs from the current candidate')
    tools = report['toolchain_before']['tools']
    observation = report['existing_rustc_observation']
    require(set(observation) == {'path', 'sha256', 'version'}
            and observation['path'] == tools['rustc']['path']
            and observation['sha256'] == tools['rustc']['sha256']
            and observation['version'].splitlines()[0] == 'rustc 1.96.0 (ac68faa20 2026-05-25)'
            and 'host: ' + runtime.TARGET in observation['version'].splitlines(),
            'reference compiler differs from the existing CI version observation')
    require(report['child_environment_changes'] == {'CARGO_HOME': str(output / 'cargo-home'),
                                                    'RUSTC': tools['rustc']['path']},
            'dependency child environment differs')
    check_commands(report['commands'], dependency_commands(tools['cargo']['path'], output),
                   output, actual_output, cwd=output / 'project')
    expected = json.loads((runtime.FIXTURE / 'dependency-authority/build-expectations.json').read_bytes())
    graph = report['actual_compile_graph']
    keys = {name + ':library' for name in (*expected['expected_features'], 'hepta-ndu-original-dependencies')}
    keys |= {name + ':build-script' for name in expected['build_script_packages']}
    require(set(graph['artifacts']) == keys and set(graph['build_scripts']) == {'generic-array'}
            and graph.get('build_finished_success') is True, 'Linux default-feature artifact graph differs')
    for key, artifact in graph['artifacts'].items():
        package, role = key.split(':')
        event = artifact['event']
        features = [] if package == 'hepta-ndu-original-dependencies' else expected['expected_features'][package]
        require(sorted(event['features']) == features and event.get('fresh') is False,
                'dependency feature set or actual-build identity differs')
        for row in artifact['files']:
            local_file(row, output, actual_output)
    _, cargo_stdout = local_file(report['commands'][1]['stdout'], output, actual_output, collect=True)
    events = [json.loads(line) for line in cargo_stdout.splitlines()]
    require(len(events) == graph['event_count'] and len(events) <= 10000
            and events[-1] == {'reason': 'build-finished', 'success': True}, 'complete Cargo event stream differs')
    emitted = [event for event in events if event.get('reason') in ('compiler-artifact', 'build-script-executed')]
    declared = [value['event'] for value in graph['artifacts'].values()]
    declared += [value['event'] for value in graph['build_scripts'].values()]
    encode = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'))
    require(sorted(map(encode, emitted)) == sorted(map(encode, declared)),
            'actual Cargo artifact/build-script events differ from the declared graph')
    require(all(event.get('reason') in ('compiler-artifact', 'build-script-executed',
                                      'compiler-message', 'build-finished') for event in events)
            and sum(event.get('reason') == 'build-finished' for event in events) == 1,
            'Cargo stream contains an extra/missing event kind')
    require(report['lock'] == report['lock_after'], 'dependency lock changed')
    local_file(report['lock']['identity'], output, actual_output)
    require(report['data_before']['vendor'] == report['data_after']['vendor']
            and report['data_before']['authority'] == report['data_after']['authority']
            and report['data_before']['archives'] == report['data_after']['archives'], 'dependency data changed')
    check_snapshot(report['data_before']['vendor'], output / 'vendor', actual_output / 'vendor')
    check_snapshot(report['data_before']['authority'], output / 'authority', actual_output / 'authority')
    check_snapshot(report['target_snapshot'], output / 'target', actual_output / 'target')
    check_snapshot(report['private_Cargo_home_snapshot'], output / 'cargo-home', actual_output / 'cargo-home')
    for row in report['data_before']['project']['files'].values():
        local_file(row, output, actual_output)
    require(set(runtime.directory_files(actual_output / 'project')['files'])
            == set(report['data_before']['project']['files']) | {'Cargo.lock'}, 'dependency project file set differs')
    require(report['actual_sha2_rlib'] in graph['artifacts']['sha2:library']['files'], 'actual SHA2 archive not in graph')
    local_file(report['actual_sha2_rlib'], output, actual_output)
    if live:
        require(actual_output == output and runtime.fixture_inputs() == report['fixture_before'],
                'live dependency fixture changed')
        require(runtime.tool_snapshot(tools['rustc']['path'], include_cargo=True) == report['toolchain_before'],
                'live dependency toolchain changed')
        for row in report['data_before']['archives'].values():
            runtime.check_identity(row)
    return report_info, report


def compiler_argv(rustc, output, dependency_output, sha2, profile, kind):
    optimization, assertions = {'O0': ('0', 'yes'), 'O3': ('3', 'no')}[profile]
    source, folder = Path(output) / 'source', Path(output) / profile
    libraries = Path(dependency_output) / 'target' / runtime.TARGET / 'debug/deps'
    common = [rustc, '--edition=2024', '--target', runtime.TARGET, '--cfg', 'feature="default"',
              '--check-cfg', 'cfg(feature, values("default", "hia-native"))', '--crate-name']
    flags = ['-C', 'opt-level=' + optimization, '-C', 'debug-assertions=' + assertions,
             '-C', 'overflow-checks=' + assertions]
    if kind == 'types':
        return common + ['codex_hepta_types', '--crate-type=rlib',
                         str(source / 'frozen/codex-rs/hepta-types/src/lib.rs')] + flags + [
                             '--extern', 'sha2=' + sha2, '-L', 'dependency=' + str(libraries),
                             '--out-dir', str(folder / 'types')]
    require(kind == 'oracle', 'unknown original compilation role')
    return common + ['hepta_ndu_original_oracle', str(source / 'oracle/main.rs')] + flags + [
        '--extern', 'codex_hepta_types=' + str(folder / 'types/libcodex_hepta_types.rlib'),
        '-L', 'dependency=' + str(folder / 'types'), '-L', 'dependency=' + str(libraries),
        '-o', str(folder / 'original-oracle')]


def admit_reference(report_path, *, expected_sha256=None, artifact_root=None, live=True):
    report_info, report = read_json(report_path)
    if expected_sha256 is not None:
        require(report_info['sha256'] == expected_sha256, 'shared original report identity changed')
    require(report.get('schema') == REFERENCE_SCHEMA and report.get('status') == 'passed'
            and report.get('passed') is True and report.get('checks') == 5
            and report.get('target') == runtime.TARGET, 'no current-candidate shared original success')
    require(report.get('Cargo_commands') == 0 and report.get('Rust_compiler_commands') == 4
            and report.get('original_Rust_processes') == 6 and report.get('native_calls') == 0
            and report.get('consumer_calls') == 0 and report.get('automatic_retries') == 0,
            'shared original command scope differs')
    require(report.get('historical_success_transferred') is False and report.get('whole_product_qualified') is False
            and report.get('numeric_expectations_computed_in_Python') is False
            and report.get('inputs_unchanged') is True and report.get('postflight_errors') == [],
            'shared original preservation or qualification scope differs')
    require(report['limits'] == {'compile_commands': 4, 'original_processes': 6, 'each_wall_seconds': 60,
                                'each_CPU_seconds': 60, 'each_output_bytes': runtime.FSIZE_CAP,
                                'child_deadline_seconds': 600, 'outer_wall_seconds_required': 610,
                                'SIGKILL_reap_seconds': 5}, 'original execution budget changed')
    output = Path(report['output_root'])
    actual_output = Path(artifact_root) / 'ndu-original-reference' if artifact_root is not None else output
    require(output.name == actual_output.name == 'ndu-original-reference', 'shared original output owner differs')
    admit_candidate(report['candidate'], artifact_root=actual_output.parent, live=live)
    require(report['source_helpers_before'] == report['source_helpers_after']
            and set(report['source_helpers_before']) == set(HELPERS), 'reference source helper identity differs')
    current_helpers = source_helpers()
    require(all(info_equal(row, current_helpers[name]) for name, row in report['source_helpers_before'].items()),
            'shared original helper differs from current candidate')
    require(report['fixture_before'] == report['fixture_after']
            and report['toolchain_before'] == report['toolchain_after']
            and report['private_source_before'] == report['private_source_after']
            and report['corpus_before'] == report['corpus_after']
            and report['environment_before'] == report['environment_after']
            and report['compiled_artifacts_before'] == report['compiled_artifacts_after'],
            'shared original before/after evidence differs')
    check_current_fixture(report['fixture_before'])
    check_snapshot(report['private_source_before'], output / 'source', actual_output / 'source')
    check_snapshot(report['corpus_before'], output / 'corpus', actual_output / 'corpus')
    dependency = report['dependency_report']
    dependency_path = Path(artifact_root) / 'reports/ndu-original-dependencies.json' if artifact_root is not None else Path(dependency['path'])
    dependency_output = Path(artifact_root) / 'ndu-original-dependencies' if artifact_root is not None else None
    dependency_info, dependency_value = admit_dependencies(dependency_path, actual_output=dependency_output, live=live)
    require(info_equal(dependency, dependency_info), 'shared dependency report changed')
    require(dependency_value['candidate'] == report['candidate'],
            'original reference and dependency stage belong to different candidates')
    original_dep_root = Path(dependency_value['output_root'])
    rustc = report['toolchain_before']['tools']['rustc']['path']
    require(info_equal(report['toolchain_before']['tools']['rustc'], dependency_value['toolchain_before']['tools']['rustc']),
            'reference and dependency compilers differ')
    expected, stdin = [], []
    for profile in ('O0', 'O3'):
        for kind in ('types', 'oracle'):
            expected.append(compiler_argv(rustc, output, original_dep_root,
                                          dependency_value['actual_sha2_rlib']['path'], profile, kind))
            stdin.append(None)
        for mode in MODES:
            expected.append([str(output / profile / 'original-oracle'), mode])
            stdin.append(report['corpus_streams'][mode]['identity'])
    check_commands(report['commands'], expected, output, actual_output, cwd=output / 'source', stdin_rows=stdin)
    for row in report['compiled_artifacts_before'].values():
        local_file(row, output, actual_output)
    by_name = {row['name']: row for row in report['commands']}
    require(set(by_name) == {profile + '-' + mode for profile in ('O0', 'O3')
                            for mode in ('types', 'oracle', *MODES)}, 'original command labels differ')
    ordinary, sequence, input_hashes, stdout_hashes, parsed, full_streams = {}, None, {}, {}, {}, {}
    for mode in MODES:
        stream_row = report['corpus_streams'][mode]
        _, input_bytes = local_file(stream_row['identity'], output, actual_output, collect=True)
        inputs = evidence.parse_inputs(mode, input_bytes, stream_row['records'])
        raw_profiles = []
        stdout_hashes[mode] = {}
        for profile in ('O0', 'O3'):
            command = by_name[profile + '-' + mode]
            require(command['stderr']['bytes'] == 0, 'original process emitted unexpected stderr')
            _, raw = local_file(command['stdout'], output, actual_output, collect=True)
            raw_profiles.append(raw)
            full_streams[profile + '-' + mode] = command['stdout']
            stdout_hashes[mode][profile] = {key: command['stdout'][key] for key in ('bytes', 'sha256')}
        rows = evidence.compare_profile_records(mode, inputs, *raw_profiles)
        parsed[mode] = rows
        if mode == 'aggregation-sequence':
            sequence = sequences.compare_original_profiles(*raw_profiles)
        else:
            ordinary[mode] = rows
        input_hashes[mode] = stream_row['identity']['sha256']
    require(len(ordinary['aggregation']) == 758 and len(ordinary['preference']) == 396
            and sequence is not None and len(sequence) == 3, 'complete shared corpus scope differs')
    _, index_raw = local_file(report['reference_index'], output, actual_output, collect=True)
    require(json.loads(index_raw) == evidence.reference_index(parsed, sequence, report['corpus_streams'], full_streams),
            'shared original index differs from its complete actual byte streams')
    require(report['complete_original_frames_per_profile'] == 1157
            and report['whole_sequence_lengths'] == [70000, 32769, 65537], 'original coverage summary differs')
    if live:
        require(actual_output == output and runtime.fixture_inputs() == report['fixture_before'],
                'live original fixture changed')
        require(runtime.tool_snapshot(rustc, include_cargo=False) == report['toolchain_before'],
                'live original compiler/sysroot changed')
    return {'report': report_info, 'report_value': report, 'dependency_report': dependency_info,
            'ordinary': ordinary, 'sequences': sequence, 'input_sha256': input_hashes,
            'stdout_identities': stdout_hashes, 'current_original_frames_per_profile': 1157,
            'native_calls': 0, 'consumer_calls': 0, 'whole_product_qualified': False}
