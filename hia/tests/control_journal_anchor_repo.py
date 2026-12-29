"""Original anchor execution and the complete current Control calling path."""
from pathlib import Path
import hashlib
import json
import os
import time
import traceback

from control_planner_journal_repo import CALLER_MODULES as JOURNAL_MODULES
from control_planner_journal_repo import OWNER_PATTERNS as JOURNAL_PATTERNS
from control_planner_journal_repo import SUPPORT as JOURNAL_SUPPORT
from control_planner_journal_repo import admit_default_projection as admit_journal_default
from control_journal_anchor_originals import CUSTODY_ENV, FIXTURE_REL, MANIFEST_SHA, REVISION, TREE, run_originals
from control_journal_anchor_projection import admit as admit_anchor_default
from prompt_portfolio_selection_repo import checked_row, command, clean_environment, track
from prompt_portfolio_selection_compile_originals import verify
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs
from fd_admission import admit as admit_fd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = ROOT / FIXTURE_REL
MODULE = 'control_journal_anchor'
CALLER_MODULES = (*JOURNAL_MODULES, MODULE)
CALLER_PLATFORM_COMPONENTS = ('fd_sync',)
PLATFORM_SOURCE_PATHS = (
    'hia/tests/fd_admission.py', 'hia/fd_build.py', 'hia/fd_archive.py',
    'hia/tests/native_archive_admission.py', 'hia/tests/native_producer_admission.py',
    'hia/build.py', 'hia/cargo_build.rs', 'hia/cargo_fd_build.rs',
    'hia/cargo_fd_elf.rs', 'hia/fd_sync.hepta', 'hia/fd_sync_syscalls.S',
    'hia/fd_sync.contract.json', 'hia/fd_sync.provenance.json',
    'codex-rs/utils/hia-native/src/fd_sync.rs',
)
OWNER_PATTERNS = (*JOURNAL_PATTERNS, 'journal_anchor_*.rs')
SUPPORT = tuple(dict.fromkeys((
    'control_journal_anchor_originals.py', 'control_journal_anchor_cases.py',
    'control_journal_anchor_native_probe.py', 'control_journal_anchor_projection.py',
    'control_journal_anchor_repo.py', 'test_control_journal_anchor_abi.py',
    'fd_admission.py', *JOURNAL_SUPPORT)))
CURRENT_APPEND = b'\n#[path = "anchor_current_access.rs"]\npub mod original_anchor_access;\n'


def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / 'network_host.so', ROOT / 'hia/network_host.hepta', args.build_profile, report)
    build = json.loads((native / 'build.json').read_bytes())
    assert set(CALLER_MODULES) <= set(build['modules']) and len(CALLER_MODULES) == 14
    assert build['build_mode'] != 'seed-only'
    assert build['toolchain']['borrowed_buffer_capacity'] == 1048576
    assert build['modules'][MODULE]['entry_profile'] == 'borrowed-buffers-u32-v1'
    path = ROOT / ('hia/' + MODULE + '.buffer_contract.json')
    track(report, path)
    contract = json.loads(path.read_bytes())
    assert contract['schema'] == 'codex.hia.control-journal-anchor-buffer-contract.v1'
    assert contract['module'] == MODULE and contract['borrowed_buffer_capacity'] == 1048576
    assert contract['native_calling_convention'] == 'borrowed-buffers-u32-v1'
    assert contract['caller_platform_components'] == list(CALLER_PLATFORM_COMPONENTS)
    assert set(CALLER_PLATFORM_COMPONENTS) <= set(build['platform_components'])
    assert (contract['reference']['revision'], contract['reference']['tree']) == (REVISION, TREE)
    assert contract['reference']['manifest_sha256'] == MANIFEST_SHA
    kernel = track(report, ROOT / ('hia/' + MODULE + '.hepta'))
    assert (kernel['bytes'], kernel['sha256']) == (contract['source_bytes'], contract['source_sha256'])
    seen = set()
    for row in contract['qualification_inputs']:
        assert set(row) == {'path', 'bytes', 'sha256', 'git_blob'}
        assert row['path'] not in seen
        seen.add(row['path'])
        checked_row(ROOT, row, report)
    assert {'hia/tests/' + name for name in SUPPORT} <= seen
    assert set(PLATFORM_SOURCE_PATHS) <= seen
    platforms = {}
    for component in CALLER_PLATFORM_COMPONENTS:
        bound = admit_fd(native, component)
        for input_path, digest in bound.items():
            assert track(report, input_path)['sha256'] == digest
        platforms[component] = dict(
            entry_profile=build['platform_components'][component]['entry_profile'],
            archive=track(report, native / ('libcodex_hia_' + component + '.a')),
            complete_platform_input_count=len(bound), file_io_executed=False)
    report['actual_caller_platform_admission'] = platforms
    assert {'codex-rs/utils/hia-native/src/' + name + '.rs' for name in CALLER_MODULES} <= seen
    for name in ('planner_journal_store.rs', 'planner_journal_store_tests.rs',
                 'journal_anchor_native.rs', 'journal_anchor_native_tests.rs', 'planner_journal_store_cas_tests.rs', 'planner_journal_durable_commit_tests.rs'):
        assert 'codex-rs/hepta-control-plane/src/' + name in seen
    for path in FIXTURE.rglob('*'):
        if path.is_file():
            assert path.relative_to(ROOT).as_posix() in seen
            track(report, path)
    for name in SUPPORT:
        track(report, HERE / name)
    assert os.environ.get(CUSTODY_ENV), 'Explicit original dependency custody is required'
    original_work = work / 'originals'
    input_path, expected = run_originals(original_work, args.rustc, report)
    assert report['original_anchor_passed'] and report['profiles_equal']
    assert report['original_anchor_final_guards_passed']
    assert report['original_case_count'] == 38822
    assert report['new_cargo_commands'] == 0 and report['sha2_dependency_mode'] == 'verified-custody'
    admit_journal_default(report)
    admit_anchor_default(ROOT, FIXTURE, report)
    deps = original_work / 'original-dependency-closure'
    expected_deps = {Path(row['path']).name for row in report['sha2_dependency_artifacts']}
    assert len(expected_deps) == 11
    assert {path.name for path in deps.iterdir() if path.is_file()} == expected_deps
    for row in report['sha2_dependency_artifacts']:
        verify(row)
        assert Path(row['path']).parent == deps
    libraries = [dict(track(report, native / name), symbol=symbol) for name, symbol in (
        (MODULE + '.so', 'f0'), ('libcodex_hia_' + MODULE + '.so', 'codex_hia_' + MODULE))]
    report['qualification_inputs'] = contract['qualification_inputs']
    return dict(native=native, libraries=libraries, contract=contract,
        rustc=args.rustc.resolve(strict=True), env=clean_environment(args.rustc),
        deps=deps, input=input_path, expected=expected)


def callers(spec, work, report):
    current = work / 'actual-current-source'
    current.mkdir()
    owner = ROOT / 'codex-rs/hepta-control-plane/src'
    selected = set()
    for pattern in OWNER_PATTERNS:
        selected.update(owner.glob(pattern))
    required = {'planner.rs', 'planner_journal.rs', 'planner_journal_store.rs',
        'planner_journal_native.rs', 'journal_native_transport.rs', 'journal_native_admission.rs',
        'journal_anchor_native.rs', 'journal_anchor_native_tests.rs', 'planner_journal_store_cas_tests.rs', 'planner_journal_durable_commit_tests.rs'}
    assert {owner / name for name in required} <= selected
    admitted = {row['path'] for row in report['qualification_inputs']}
    copied = []
    for path in sorted(selected):
        assert path.relative_to(ROOT).as_posix() in admitted
        raw = path.read_bytes()
        source = track(report, path)
        suffix = CURRENT_APPEND if path.name == 'planner_journal_store.rs' else b''
        target = current / path.name
        with target.open('xb') as stream:
            stream.write(raw + suffix)
        assert target.read_bytes()[:len(raw)] == raw
        copied.append(dict(original=source, copy=track(report, target),
            production_prefix_byte_identical=True, appended_test_bytes=len(suffix),
            appended_test_sha256=hashlib.sha256(suffix).hexdigest()))
    for name, destination in [('driver_actual.rs.txt', 'main.rs'),
                              ('driver_actual_bridge.rs.txt', 'anchor_current_access.rs')]:
        target = current / destination
        with target.open('xb') as stream:
            stream.write((FIXTURE / name).read_bytes())
        copied.append(track(report, target))
    assert (FIXTURE / 'driver_actual.rs.txt').read_bytes() == (FIXTURE / 'driver_original.rs.txt').read_bytes()
    bridge_source = ROOT / 'codex-rs/utils/hia-native/src/lib.rs'
    track(report, bridge_source)
    track(report, bridge_source.parent / 'borrowed.rs')
    linked = (*CALLER_MODULES, *CALLER_PLATFORM_COMPONENTS)
    for module in linked:
        track(report, bridge_source.parent / (module + '.rs'))
        track(report, spec['native'] / ('libcodex_hia_' + module + '.a'))
    features = [part for module in linked for part in ('--cfg', 'feature="' + module.replace('_', '-') + '"')]
    archives = [part for module in linked for part in ('-l', 'static=codex_hia_' + module)]
    profiles = {}
    expected = spec['expected'].read_bytes()
    for profile, row in report['original_profiles'].items():
        verify(row['binary'])
        verify(row['types'])
        bridge = work / ('libcodex_utils_hia_native-' + profile + '.rlib')
        common = [spec['rustc'], '--edition=2024', '-C', 'opt-level=' + row['opt_level'],
            '-C', 'overflow-checks=' + row['overflow_checks'], '-L', 'dependency=' + str(spec['deps'])]
        command(common + ['--crate-name', 'codex_utils_hia_native', '--crate-type', 'rlib',
            '--cfg', 'feature="hia-native"', *features, bridge_source,
            '-L', 'native=' + str(spec['native']), *archives, '-o', bridge],
            work, 'actual-bridge-compile-' + profile, report, spec['env'], 300)
        track(report, bridge)
        for feature in ('default', 'native'):
            name = profile + '-' + feature
            binary = work / ('actual-caller-' + name)
            extra = [] if feature == 'default' else ['--cfg', 'feature="hia-native"',
                '--extern', 'codex_utils_hia_native=' + str(bridge), '-L', 'native=' + str(spec['native'])]
            command(common + ['--crate-name', 'control_journal_anchor_actual', current / 'main.rs',
                '--extern', 'codex_hepta_types=' + row['types']['path'], *extra, '-o', binary],
                work, 'actual-current-compile-' + name, report, spec['env'], 300)
            output = command([binary], work, 'actual-current-results-' + name,
                report, spec['env'], 60, stdin=spec['input'])
            assert output.read_bytes() == expected, name
            profiles[name] = dict(passed=True, binary=track(report, binary), bridge=track(report, bridge),
                output=track(report, output), original_cases=38822, hia_native=feature == 'native',
                opt_level=row['opt_level'], overflow_checks=row['overflow_checks'])
    assert len(profiles) == 4
    report.update(actual_current_source=copied, actual_current_profiles=profiles,
        actual_current_default_and_native_equal=True, actual_caller_native_modules=list(CALLER_MODULES),
        actual_caller_platform_components=list(CALLER_PLATFORM_COMPONENTS),
        whole_original_driver_unchanged=True,
        caller_scope='Complete current Planner, Journal and anchor store with fourteen-family native linkage '
        'and the separately admitted fd_sync platform component; '
        'four complete original result streams. Linkage does not establish execution of other operators. '
        'The complete owner suites, nine native anchor unit tests, file durability and activation are separate.')


def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix('.originals')
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema='codex.hia.control-journal-anchor-abi.v1', passed=False, inputs={},
        original_revision=REVISION, original_tree=TREE, machine_code_execution=False,
        whole_owner_migrated=False, whole_owner_qualified=False, whole_product_qualified=False,
        original_unit_tests_executed=False, native_nine_unit_tests_executed=False,
        file_io_executed=False, durable_store_qualified=False, writer_qualification=False,
        original_rust_compile_timeout_seconds=300, original_rust_execution_timeout_seconds=60,
        skipped=0, retries=0, borrowed_buffer_capacity=1048576)
    failure = None
    started = time.monotonic()
    try:
        spec = prepare(args, work, report)
        execute(spec, work, report)
        callers(spec, work, report)
        report['passed'] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error_type=type(error).__name__, error=str(error),
            traceback=traceback.format_exc())
    finally:
        if 'original_toolchain' in report:
            try:
                row = report['original_toolchain']['before']
                verify(row)
                before = json.loads(Path(row['path']).read_bytes())
                after = original_toolchain_snapshot(args.rustc.resolve(strict=True),
                    'x86_64-unknown-linux-gnu', report, record_inputs=False)
                path = work / 'complete-toolchain-after.json'
                path.write_text(json.dumps(after, sort_keys=True, indent=2) + '\n')
                report['complete_toolchain_after'] = track(report, path)
                assert before == after, 'toolchain changed during complete anchor gate'
            except BaseException as error:
                report['passed'] = False
                failure = failure or error
                report['toolchain_recheck_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        try:
            assert recheck_inputs(report)
            report['all_final_input_guards_passed'] = True
        except BaseException as error:
            report['passed'] = False
            failure = failure or error
            report['input_recheck_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        observation = work / 'native-probe/receipt.json'
        if observation.is_file():
            try:
                value = json.loads(observation.read_bytes())
                report['native_execution_observation'] = dict(report=track(report, observation),
                    calls=value['calls'], passed=value['passed'])
                report['machine_code_execution'] = value['calls'] > 0
            except BaseException as error:
                report['passed'] = False
                failure = failure or error
                report['native_observation_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        report['elapsed_seconds'] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('x') as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2) + '\n')
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ('passed', 'original_case_count', 'native_call_total')}, sort_keys=True))
