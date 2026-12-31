"""Complete original Journal, planner and real types from one immutable Git revision."""
from collections import Counter
from pathlib import Path
import hashlib, json, os, struct, traceback

import control_candidate_digest_originals as frozen
from control_planner_journal_cases import write_corpus
from prompt_portfolio_selection_repo import checked_row, command, compiler, track
from prompt_local_shadow_encoding_dependencies import prepare_sha2
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE_REL = 'hia/tests/fixtures/control_planner_journal'
REVISION = frozen.REVISION
TREE = frozen.TREE
MANIFEST_SHA = '08d87bb9b725dadd982b17d622b20fad76be31bd26f946ae0a6a90ee5a14bed4'
CUSTODY_ENV = frozen.CUSTODY_ENV
APPEND = b'\n#[path = "journal_original_bridge.rs"]\npub mod original_access;\n'

def records(path):
    with Path(path).open('rb') as stream:
        while header := stream.read(8):
            assert len(header) == 8
            size = struct.unpack('<Q', header)[0]
            raw = stream.read(size)
            assert len(raw) == size
            yield raw

def frozen_sources(work, report, repo=ROOT, fixture_repo=ROOT):
    fixture = fixture_repo / FIXTURE_REL
    path = fixture / 'manifest.json'
    assert track(report, path)['sha256'] == MANIFEST_SHA
    manifest = json.loads(path.read_bytes())
    assert manifest['schema'] == 'codex.hia.control-planner-journal-original.v1'
    assert (manifest['revision'], manifest['tree']) == (REVISION, TREE)
    assert manifest['candidate_authority_manifest_sha256'] == frozen.MANIFEST_SHA
    assert manifest['original_usize_bits'] == 64 and manifest['original_test_count'] == 8
    authority = work / 'complete-planner-authority'
    authority.mkdir()
    retained, lock, planner_manifest = frozen._frozen(repo, fixture_repo, authority,
        report, checked_row, track)
    planner = (retained / 'planner.rs').read_bytes()
    assert planner.endswith(frozen.APPEND)
    planner = planner[:-len(frozen.APPEND)]
    assert planner == frozen._git(repo, 'blob', REVISION + ':codex-rs/hepta-control-plane/src/planner.rs')
    targets = {'planner.rs': planner}
    for source_path in planner_manifest['types_source_paths']:
        relative = Path(source_path).relative_to('codex-rs/hepta-types/src')
        targets['types/src/' + relative.as_posix()] = (retained / 'types/src' / relative).read_bytes()
    assert set(manifest['files']) == {
        'codex-rs/hepta-control-plane/src/' + name for name in
        ('planner_journal.rs', 'planner_journal_tests.rs', 'planner_journal_store.rs')}
    for source_path, row in manifest['files'].items():
        raw = checked_row(fixture_repo, row, report).read_bytes()
        assert row['source_path'] == source_path
        assert raw == frozen._git(repo, 'blob', REVISION + ':' + source_path)
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['source_git_blob']
        name = Path(source_path).name
        targets[name] = raw + (APPEND if name == 'planner_journal.rs' else b'')
    for name, destination in [('driver_original.rs.txt', 'main.rs'),
                              ('driver_original_bridge.rs.txt', 'journal_original_bridge.rs')]:
        track(report, fixture / name)
        targets[destination] = (fixture / name).read_bytes()
    original = work / 'journal-original-source'
    original.mkdir()
    materialized = []
    for name, raw in targets.items():
        path = original / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        assert path.read_bytes() == raw and path.stat().st_nlink == 1
        materialized.append(track(report, path))
    assert (original / 'planner_journal.rs').read_bytes()[:-len(APPEND)] == frozen._git(
        repo, 'blob', REVISION + ':codex-rs/hepta-control-plane/src/planner_journal.rs')
    report['journal_original_source_authority'] = manifest
    report['journal_materialized_inputs'] = materialized
    report['journal_original_materialization'] = dict(whole_journal_original_prefix_unchanged=True,
        whole_planner_unchanged=True, complete_original_types_source_files=50,
        appended_access_module='original_access', copied_semantic_algorithms=False,
        original_default_features=True, original_eight_tests_preserved=True,
        store_source_preserved_but_not_executed=True)
    return original, lock, planner_manifest

def run_originals(work, rustc, report):
    work = Path(work).resolve()
    assert not work.exists() and not work.is_relative_to(ROOT)
    assert os.environ.get(CUSTODY_ENV), 'Explicit original dependency custody is required'
    work.mkdir(parents=True)
    report.setdefault('inputs', {})
    report.update(original_journal_passed=False, original_rust_compile_timeout_seconds=300,
        original_rust_execution_timeout_seconds=60, original_journal_retries=0,
        original_journal_skips=0, python_semantic_oracle=False)
    failure = before = current_rustc = input_path = expected = None
    try:
        for name in ('control_planner_journal_originals.py', 'control_planner_journal_cases.py',
                     'control_candidate_digest_originals.py', 'control_candidate_digest_cases.py',
                     'prompt_portfolio_selection_repo.py', 'prompt_portfolio_selection_compile_originals.py',
                     'prompt_local_shadow_encoding_dependencies.py', 'prompt_local_shadow_encoding_dependency_custody.py',
                     'intuition_request_admission_dependencies.py', 'intuition_request_admission_oracle.py',
                     'test_network_host_abi.py'):
            track(report, HERE / name)
        current_rustc, env = compiler(rustc, work, report)
        before = original_toolchain_snapshot(current_rustc, 'x86_64-unknown-linux-gnu', report, record_inputs=True)
        before_path = work / 'original-toolchain-before.json'
        before_path.write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
        report['original_toolchain'] = {'before': track(report, before_path), 'unchanged': False}
        original, lock, manifest = frozen_sources(work, report)
        dependency = work / 'dependency-authority'
        dependency.mkdir()
        lock_path = dependency / 'original_Cargo.lock'
        lock_path.write_bytes(lock)
        sha2, deps = prepare_sha2(work, current_rustc, 'x86_64-unknown-linux-gnu', dependency,
            {'original_cargo_lock': track(report, lock_path), 'sha2_packages': manifest['sha2_packages']},
            report, original_lock_sha256=frozen.LOCK_SHA)
        assert report['new_cargo_commands'] == 0 and report['sha2_dependency_mode'] == 'verified-custody'
        corpus = write_corpus(work / 'corpus')
        report['journal_corpus'] = corpus
        input_path = Path(corpus['input']['path'])
        track(report, input_path)
        track(report, Path(corpus['rows']['path']))
        builds = work / 'builds'
        builds.mkdir()
        profiles, outputs = {}, {}
        for name, opt, checks in [('checked', '0', 'yes'), ('optimized', '2', 'no')]:
            types = builds / ('libtypes-' + name + '.rlib')
            binary = builds / ('journal-' + name)
            common = [current_rustc, '--edition=2024', '-C', 'opt-level=' + opt,
                '-C', 'overflow-checks=' + checks, '-L', 'dependency=' + str(deps)]
            command(common + ['--crate-name', 'codex_hepta_types', '--crate-type', 'rlib',
                original / 'types/src/lib.rs', '--extern', 'sha2=' + str(sha2), '-o', types],
                work, 'original-types-' + name, report, env, 300)
            command(common + ['--crate-name', 'control_planner_journal_original', original / 'main.rs',
                '--extern', 'codex_hepta_types=' + str(types), '-o', binary],
                work, 'original-journal-' + name, report, env, 300)
            outputs[name] = command([binary], work, 'original-results-' + name, report, env, 60, stdin=input_path)
            profiles[name] = dict(binary=track(report, binary), types=track(report, types),
                output=track(report, outputs[name]), opt_level=opt, overflow_checks=checks)
        assert outputs['checked'].read_bytes() == outputs['optimized'].read_bytes()
        report['original_profiles'] = profiles
        report['original_profiles_equal'] = True
        expected = outputs['checked']
        request_path, semantic_path = work / 'original-requests.bin', work / 'original-semantic.bin'
        statuses, modes = Counter(), Counter()
        count = maximum_source = maximum_actual_wire = 0
        with request_path.open('xb') as requests, semantic_path.open('xb') as semantics:
            for raw in records(expected):
                size = struct.unpack_from('<Q', raw)[0]
                source = raw[8:8 + size]
                offset = 8 + size
                semantic_size = struct.unpack_from('<Q', raw, offset)[0]
                semantic = raw[offset + 8:]
                assert len(semantic) == semantic_size
                requests.write(struct.pack('<Q', len(source)) + source)
                semantics.write(struct.pack('<Q', len(semantic)) + semantic)
                statuses[str(struct.unpack_from('<Q', semantic)[0])] += 1
                mode = struct.unpack_from('<Q', source, 8)[0]
                modes[str(mode)] += 1
                maximum_source = max(maximum_source, len(source))
                if mode == 0:
                    maximum_actual_wire = max(maximum_actual_wire, struct.unpack_from('<Q', source, 16)[0])
                count += 1
        assert count == corpus['case_count'] == 3478
        assert set(map(int, statuses)) == set(range(16))
        report.update(original_journal_passed=True, original_case_count=count,
            journal_status_counts=dict(statuses), journal_mode_counts=dict(modes),
            maximum_source_bytes=maximum_source, maximum_actual_original_wire_bytes=maximum_actual_wire,
            journal_requests=track(report, request_path), journal_semantics=track(report, semantic_path),
            original_state_unchanged_on_error=True)
    except BaseException as error:
        failure = error
        report.update(original_journal_passed=False,
            original_journal_failure=dict(error=repr(error), traceback=traceback.format_exc()))
    finally:
        if before is not None:
            try:
                after = original_toolchain_snapshot(current_rustc, 'x86_64-unknown-linux-gnu', report, record_inputs=False)
                after_path = work / 'original-toolchain-after.json'
                after_path.write_text(json.dumps(after, sort_keys=True, indent=2) + '\n')
                report['original_toolchain'].update(after=track(report, after_path), unchanged=before == after)
                assert before == after
            except BaseException as error:
                failure = failure or error
                report.update(original_journal_passed=False, original_toolchain_recheck_error=repr(error))
        try:
            assert recheck_inputs(report)
        except BaseException as error:
            failure = failure or error
            report.update(original_journal_passed=False, original_inputs_recheck_error=repr(error))
        (work / 'original-journal-report.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    if failure is not None:
        raise failure
    return input_path, expected
