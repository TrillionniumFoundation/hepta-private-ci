"""Complete original execution and actual Journal/Planner native calling path."""
from pathlib import Path
import hashlib, json, os, time, traceback

from control_candidate_digest_repo import CALLER_MODULES as PLANNER_MODULES, OWNER_PATTERNS as PLANNER_PATTERNS, SUPPORT as PLANNER_SUPPORT
from control_candidate_digest_originals import FIXTURE_REL as PLANNER_FIXTURE, MANIFEST_SHA as PLANNER_MANIFEST
from control_planner_journal_originals import CUSTODY_ENV, FIXTURE_REL, MANIFEST_SHA, REVISION, TREE, APPEND, run_originals
from control_planner_journal_protocol import capture_rows, split_records
from control_planner_journal_reply_mutations import write_admission
from prompt_portfolio_selection_repo import checked_row, command, clean_environment, track
from prompt_portfolio_selection_compile_originals import verify
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = ROOT / FIXTURE_REL
MODULE = 'control_planner_journal'
CALLER_MODULES = (*PLANNER_MODULES, MODULE)
OWNER_PATTERNS = (*PLANNER_PATTERNS, 'journal_native_*.rs')
SUPPORT = (
    'control_planner_journal_originals.py', 'control_planner_journal_cases.py',
    'control_planner_journal_native_probe.py', 'control_planner_journal_protocol.py',
    'control_planner_journal_reply_mutations.py', 'control_planner_journal_repo.py',
    'test_control_planner_journal_abi.py', 'control_digest_stream_evidence.py',
    'control_candidate_digest_originals.py', 'control_candidate_digest_cases.py',
    'control_candidate_digest_repo.py', 'control_digest_default_projection.py',
    'prompt_portfolio_selection_repo.py', 'prompt_portfolio_selection_compile_originals.py',
    'prompt_local_shadow_encoding_dependencies.py', 'prompt_local_shadow_encoding_dependency_custody.py',
    'intuition_request_admission_dependencies.py', 'intuition_request_admission_oracle.py',
    'test_network_host_abi.py')
SUPPORT = tuple(dict.fromkeys((*SUPPORT, *PLANNER_SUPPORT)))
ACTUAL_FILES = {
    'driver_actual.rs.txt': 'main.rs',
    'driver_actual_bridge.rs.txt': 'journal_current_bridge.rs',
    'driver_admission_bridge.rs.txt': 'journal_admission_bridge.rs',
    'driver_original_bridge.rs.txt': 'journal_original_bridge.rs',
}

def admit_default_projection(report):
    from control_digest_default_projection import admit
    admit(ROOT, ROOT / PLANNER_FIXTURE, PLANNER_MANIFEST, report)
    current = ROOT / 'codex-rs/hepta-control-plane/src/planner_journal.rs'
    track(report, current)
    raw = current.read_bytes()
    module = b'#[cfg(feature = "hia-native")]\n#[path = "planner_journal_native.rs"]\nmod native;\n\n'
    disabled = b'#[cfg(not(feature = "hia-native"))]\n'
    hashed = b'#[cfg(any(not(feature = "hia-native"), test))]\n'
    assert raw.count(module) == 1 and raw.count(disabled) == 4 and raw.count(hashed) == 1
    inverse = raw.replace(module, b'').replace(disabled, b'').replace(hashed, b'')
    manifest = json.loads((FIXTURE / 'manifest.json').read_bytes())
    reference = checked_row(ROOT, manifest['files']['codex-rs/hepta-control-plane/src/planner_journal.rs'], report)
    assert inverse == reference.read_bytes()
    report['journal_complete_default_projection_equal'] = True

def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / 'network_host.so', ROOT / 'hia/network_host.hepta', args.build_profile, report)
    build = json.loads((native / 'build.json').read_bytes())
    assert set(CALLER_MODULES) <= set(build['modules']) and len(CALLER_MODULES) == 13
    assert build['build_mode'] != 'seed-only'
    assert build['toolchain']['borrowed_buffer_capacity'] == 1048576
    assert build['modules'][MODULE]['entry_profile'] == 'borrowed-buffers-u32-v1'
    path = ROOT / ('hia/' + MODULE + '.buffer_contract.json')
    track(report, path)
    contract = json.loads(path.read_bytes())
    assert contract['schema'] == 'codex.hia.control-planner-journal-buffer-contract.v1'
    assert contract['module'] == MODULE and contract['borrowed_buffer_capacity'] == 1048576
    assert contract['native_calling_convention'] == 'borrowed-buffers-u32-v1'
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
    assert {'codex-rs/utils/hia-native/src/' + name + '.rs' for name in CALLER_MODULES} <= seen
    assert {'hia/build.py', 'hia/toolchain.json', 'codex-rs/hepta-control-plane/src/planner_journal_tests.rs',
        'codex-rs/hepta-control-plane/src/planner_journal_native_tests.rs'} <= seen
    for name in SUPPORT:
        track(report, HERE / name)
    for name in (*ACTUAL_FILES, 'journal-append.rs.txt', 'native-append.rs.txt', 'driver_original.rs.txt'):
        track(report, FIXTURE / name)
        assert str((FIXTURE / name).relative_to(ROOT)) in seen
    assert os.environ.get(CUSTODY_ENV), 'Explicit original dependency custody is required'
    original_work = work / 'originals'
    input_path, expected = run_originals(original_work, args.rustc, report)
    assert report['original_journal_passed'] and report['original_profiles_equal']
    assert report['new_cargo_commands'] == 0 and report['sha2_dependency_mode'] == 'verified-custody'
    admit_default_projection(report)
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
    return dict(native=native, libraries=libraries, contract=contract, rustc=args.rustc.resolve(strict=True),
        env=clean_environment(args.rustc), deps=deps, input=input_path, expected=expected,
        reference_source=original_work / 'journal-original-source')

def callers(spec, work, report):
    current = work / 'actual-current-source'
    current.mkdir()
    owner = ROOT / 'codex-rs/hepta-control-plane/src'
    selected = set()
    for pattern in OWNER_PATTERNS:
        selected.update(owner.glob(pattern))
    assert {owner / name for name in ('planner.rs', 'planner_journal.rs',
        'planner_journal_native.rs', 'journal_native_transport.rs', 'journal_native_admission.rs')} <= selected
    admitted = {row['path'] for row in report['qualification_inputs']}
    copied = []
    for path in sorted(selected):
        assert path.relative_to(ROOT).as_posix() in admitted
        raw = path.read_bytes()
        original = track(report, path)
        suffix = b''
        if path.name == 'planner_journal.rs':
            suffix = (FIXTURE / 'journal-append.rs.txt').read_bytes()
        elif path.name == 'planner_journal_native.rs':
            suffix = (FIXTURE / 'native-append.rs.txt').read_bytes()
        target = current / path.name
        with target.open('xb') as stream:
            stream.write(raw + suffix)
        assert target.read_bytes()[:len(raw)] == raw
        copied.append(dict(original=original, copy=track(report, target),
            production_prefix_byte_identical=True, appended_test_bytes=len(suffix),
            appended_test_sha256=hashlib.sha256(suffix).hexdigest()))
    for name, destination in ACTUAL_FILES.items():
        target = current / destination
        with target.open('xb') as stream:
            stream.write((FIXTURE / name).read_bytes())
        copied.append(track(report, target))
    reference = spec['reference_source'] / 'planner_journal.rs'
    assert reference.read_bytes().endswith(APPEND)
    target = current / 'reference_journal.rs'
    target.write_bytes(reference.read_bytes())
    copied.append(track(report, target))
    bridge_source = ROOT / 'codex-rs/utils/hia-native/src/lib.rs'
    track(report, bridge_source)
    track(report, bridge_source.parent / 'borrowed.rs')
    for module in CALLER_MODULES:
        track(report, bridge_source.parent / (module + '.rs'))
        track(report, spec['native'] / ('libcodex_hia_' + module + '.a'))
    features = [part for module in CALLER_MODULES for part in ('--cfg', 'feature="' + module.replace('_', '-') + '"')]
    archives = [part for module in CALLER_MODULES for part in ('-l', 'static=codex_hia_' + module)]
    recipes = split_records(spec['input'].read_bytes())
    requests = split_records(Path(report['journal_requests']['path']).read_bytes())
    semantics = split_records(Path(report['journal_semantics']['path']).read_bytes())
    results, defaults = {}, {}
    first_capture = first_admission = None
    for name, row in report['original_profiles'].items():
        verify(row['binary'])
        verify(row['types'])
        bridge = work / ('libcodex_utils_hia_native-' + name + '.rlib')
        binary = work / ('actual-caller-' + name)
        default_binary = work / ('actual-default-' + name)
        common = [spec['rustc'], '--edition=2024', '-C', 'opt-level=' + row['opt_level'],
            '-C', 'overflow-checks=' + row['overflow_checks'], '-L', 'dependency=' + str(spec['deps'])]
        command(common + ['--crate-name', 'control_planner_journal_actual_default', current / 'main.rs',
            '--extern', 'codex_hepta_types=' + row['types']['path'], '-o', default_binary],
            work, 'actual-default-compile-' + name, report, spec['env'], 300)
        default_output = command([default_binary], work, 'actual-default-results-' + name,
            report, spec['env'], 60, stdin=spec['input'])
        assert default_output.read_bytes() == spec['expected'].read_bytes()
        defaults[name] = dict(passed=True, binary=track(report, default_binary),
            output=track(report, default_output), original_cases=3478, hia_native=False,
            opt_level=row['opt_level'], overflow_checks=row['overflow_checks'])
        command(common + ['--crate-name', 'codex_utils_hia_native', '--crate-type', 'rlib',
            '--cfg', 'feature="hia-native"', *features, bridge_source,
            '-L', 'native=' + str(spec['native']), *archives, '-o', bridge],
            work, 'actual-bridge-compile-' + name, report, spec['env'], 300)
        command(common + ['--crate-name', 'control_planner_journal_actual_caller', '--cfg', 'feature="hia-native"',
            current / 'main.rs', '--extern', 'codex_hepta_types=' + row['types']['path'],
            '--extern', 'codex_utils_hia_native=' + str(bridge), '-L', 'native=' + str(spec['native']), '-o', binary],
            work, 'actual-caller-compile-' + name, report, spec['env'], 300)
        actual = command([binary], work, 'actual-caller-results-' + name, report, spec['env'], 60, stdin=spec['input'])
        assert actual.read_bytes() == spec['expected'].read_bytes()
        capture = command([binary, 'capture'], work, 'actual-capture-' + name, report, spec['env'], 60, stdin=spec['input'])
        frames, samples = capture_rows(capture.read_bytes(), requests, semantics)
        capture_sha = hashlib.sha256(capture.read_bytes()).hexdigest()
        assert first_capture is None or first_capture == capture_sha
        first_capture = capture_sha
        mutation_path = work / ('typed-admission-' + name + '.bin')
        expected, metadata = write_admission(mutation_path, recipes, frames, samples)
        track(report, mutation_path)
        required = spec['contract']['typed_admission']
        assert metadata['positive'] == required['positive_per_profile'] == 3478
        assert metadata['negative'] >= required['negative_minimum_per_profile'] == 20868
        for group in ('written', 'output-extent', 'workspace-extent', 'echo', 'workspace-guard', 'version'):
            assert metadata['groups']['all/' + group] == 3478
        assert {frames[index].status for index in samples} == set(range(16))
        assert {frames[index].mode for index in samples} == set(range(4))
        metadata_path = work / ('typed-admission-' + name + '.json')
        metadata_path.write_text(json.dumps(metadata, sort_keys=True, indent=2) + '\n')
        track(report, metadata_path)
        admission = command([binary, 'admit'], work, 'actual-admission-' + name,
            report, spec['env'], 60, stdin=mutation_path)
        assert split_records(admission.read_bytes()) == expected
        assert first_admission is None or first_admission == metadata['input_sha256']
        first_admission = metadata['input_sha256']
        results[name] = dict(passed=True, binary=track(report, binary), bridge=track(report, bridge),
            output=track(report, actual), capture=track(report, capture), explicit_captured_native_calls=len(frames),
            positive_admission=metadata['positive'], negative_admission=metadata['negative'],
            selected_actual_frames=samples, admission_input=track(report, mutation_path),
            admission_output=track(report, admission), admission_metadata=track(report, metadata_path))
    report.update(actual_current_source=copied, actual_safe_caller_profiles=results,
        actual_current_default_profiles=defaults, actual_current_default_and_native_equal=True,
        actual_caller_native_modules=list(CALLER_MODULES), actual_captures_equal=True,
        actual_admission_inputs_equal=True,
        caller_scope='Complete current Journal and thirteen-family Planner linkage; four original result streams, '
        'whole caches, actual constructor/bridge captures and private admission. Owner suites, file durability, '
        'activation and authentication of coherently forged digest copies or unused hash temporaries remain separate.')

def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix('.originals')
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema='codex.hia.control-planner-journal-abi.v1', passed=False, inputs={},
        original_revision=REVISION, original_tree=TREE, machine_code_execution=False,
        whole_owner_migrated=False, whole_product_qualified=False, writer_qualification=False,
        runtime_agentd_call_claimed=False, durable_store_qualified=False,
        original_eight_unit_tests_executed=False, native_ten_unit_tests_executed=False,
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
                assert before == after, 'toolchain changed during complete Journal gate'
            except BaseException as error:
                report['passed'] = False
                failure = failure or error
                report['toolchain_recheck_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        try:
            assert recheck_inputs(report)
        except BaseException as error:
            report['passed'] = False
            failure = failure or error
            report['input_recheck_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        observation = work / 'native-probe/receipt.json'
        if observation.is_file():
            try:
                value = json.loads(observation.read_bytes())
                report['native_execution_observation'] = dict(report=track(report, observation),
                    calls=value['calls'], verified_native_calls=value['verified_native_calls'], passed=value['passed'])
            except BaseException as error:
                report['passed'] = False
                failure = failure or error
                report['native_observation_failure'] = dict(error=repr(error), traceback=traceback.format_exc())
        evidence = work / 'native-probe/native-calls.jsonl'
        report['machine_code_execution'] = evidence.is_file() and evidence.stat().st_size > 0
        report['elapsed_seconds'] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('x') as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2) + '\n')
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ('passed', 'original_case_count', 'native_call_total')}, sort_keys=True))
