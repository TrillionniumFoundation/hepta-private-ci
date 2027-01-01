"""Execute complete original Anchor/store, planner, Journal and real type sources."""

from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import re
import struct
import traceback

import control_planner_journal_originals as frozen
from control_journal_anchor_cases import write_corpus
from prompt_portfolio_selection_repo import checked_row, command, compiler, track
from prompt_local_shadow_encoding_dependencies import prepare_sha2
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE_REL = 'hia/tests/fixtures/control_journal_anchor'
REVISION = '0da1f70e8f3e00b2dcd152c6ebb2c492c9e2f869'
TREE = 'cf59c02c3ac289985625e60c7964acf247a2562a'
MANIFEST_SHA = '4031e03656ae93f299c4f41d16f413fc599a8fd5d7e0ea19f4b0d9c9a3dc9e5c'
CUSTODY_ENV = frozen.CUSTODY_ENV
STORE_PATH = 'codex-rs/hepta-control-plane/src/planner_journal_store.rs'
STORE_TEST_PATH = 'codex-rs/hepta-control-plane/src/planner_journal_store_tests.rs'
STORE_SHA = 'ab0c191b0abe7ea789f9bd2d2f034ed27fc7410299c9a8e72963fd53f7ec7211'
STORE_TEST_SHA = 'e9f1187a712d4fd7cc7eea83133edfccb74a30108203b2186a646a2f7b79cc7d'
APPEND = b'\n#[path = "anchor_original_access.rs"]\npub mod original_anchor_access;\n'


def records(path):
    with Path(path).open('rb') as stream:
        while header := stream.read(8):
            assert len(header) == 8
            length = struct.unpack('<Q', header)[0]
            raw = stream.read(length)
            assert len(raw) == length
            yield raw


def frozen_sources(work, report, repo=ROOT, fixture_repo=ROOT):
    fixture = fixture_repo / FIXTURE_REL
    manifest_path = fixture / 'manifest.json'
    assert track(report, manifest_path)['sha256'] == MANIFEST_SHA
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest['schema'] == 'codex.hia.control-journal-anchor-original.v1'
    assert (manifest['revision'], manifest['tree']) == (REVISION, TREE)
    assert (frozen.REVISION, frozen.TREE) == (REVISION, TREE)
    assert manifest['journal_authority_manifest_sha256'] == frozen.MANIFEST_SHA
    assert manifest['original_usize_bits'] == 64
    assert manifest['complete_type_source_files'] == 50
    assert set(manifest['files']) == {STORE_PATH, STORE_TEST_PATH}
    assert set(manifest['drivers']) == {'driver_original.rs.txt', 'driver_original_bridge.rs.txt'}

    authority = work / 'complete-original-authority'
    authority.mkdir()
    retained, lock, planner_manifest = frozen.frozen_sources(
        authority, report, repo=repo, fixture_repo=fixture_repo)
    journal = (retained / 'planner_journal.rs').read_bytes()
    assert journal.endswith(frozen.APPEND)
    journal = journal[:-len(frozen.APPEND)]
    assert journal == frozen.frozen._git(
        repo, 'blob', REVISION + ':codex-rs/hepta-control-plane/src/planner_journal.rs')

    originals = {}
    for source_path, expected_sha in [(STORE_PATH, STORE_SHA), (STORE_TEST_PATH, STORE_TEST_SHA)]:
        row = manifest['files'][source_path]
        assert row['source_path'] == source_path
        assert row['path'] == FIXTURE_REL + '/original/' + source_path + '.txt'
        raw = checked_row(fixture_repo, row, report).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected_sha
        assert raw == frozen.frozen._git(repo, 'blob', REVISION + ':' + source_path)
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['source_git_blob']
        originals[source_path] = raw
    store = originals[STORE_PATH]
    store_tests = originals[STORE_TEST_PATH]
    assert store == (retained / 'planner_journal_store.rs').read_bytes()
    original_test_count = len(re.findall(rb'(?m)^\s*#\[test\]\s*$', store_tests))
    assert original_test_count == manifest['original_test_count'] == 4

    targets = {
        'planner.rs': (retained / 'planner.rs').read_bytes(),
        'planner_journal.rs': journal,
        'planner_journal_tests.rs': (retained / 'planner_journal_tests.rs').read_bytes(),
        'planner_journal_store.rs': store + APPEND,
        'planner_journal_store_tests.rs': store_tests,
    }
    for name, destination in [('driver_original.rs.txt', 'main.rs'),
                              ('driver_original_bridge.rs.txt', 'anchor_original_access.rs')]:
        row = manifest['drivers'][name]
        assert row['path'] == FIXTURE_REL + '/' + name
        targets[destination] = checked_row(fixture_repo, row, report).read_bytes()
    for source_path in planner_manifest['types_source_paths']:
        relative = Path(source_path).relative_to('codex-rs/hepta-types/src')
        targets['types/src/' + relative.as_posix()] = (retained / 'types/src' / relative).read_bytes()
    assert len(planner_manifest['types_source_paths']) == 50 and len(targets) == 57

    original = work / 'anchor-original-source'
    original.mkdir()
    materialized = []
    for relative, raw in targets.items():
        path = original / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        assert path.read_bytes() == raw and path.stat().st_nlink == 1
        materialized.append(track(report, path))
    assert (original / 'planner_journal_store.rs').read_bytes()[:-len(APPEND)] == store
    report['anchor_original_source_authority'] = manifest
    report['anchor_original_materialization'] = dict(
        original_revision=REVISION, original_tree=TREE,
        complete_original_store_prefix_sha256=STORE_SHA,
        complete_original_store_tests_sha256=STORE_TEST_SHA,
        complete_original_type_files=50, original_store_test_count=original_test_count,
        materialized_files=materialized, whole_original_planner_and_journal_unchanged=True,
        original_store_tests_preserved=True, original_store_tests_executed=False,
        copied_semantic_algorithms=False,
        access_module='Three wrappers invoke the original private functions; public CAS uses the original trait')
    return original, lock, planner_manifest


def run_originals(work, rustc, report):
    work = Path(work).resolve()
    assert not work.exists() and not work.is_relative_to(ROOT)
    assert os.environ.get(CUSTODY_ENV), 'Explicit original dependency custody is required'
    work.mkdir(parents=True)
    report.setdefault('inputs', {})
    report.update(original_anchor_passed=False, original_compile_timeout_seconds=300,
                  original_execution_timeout_seconds=60, original_anchor_retries=0,
                  original_anchor_skips=0, python_semantic_oracle=False,
                  original_anchor_final_guards_passed=False)
    failure = before_toolchain = current_rustc = input_path = expected = None
    try:
        for name in ('control_journal_anchor_originals.py', 'control_journal_anchor_cases.py',
                     'control_planner_journal_originals.py', 'control_planner_journal_cases.py',
                     'control_candidate_digest_originals.py', 'control_candidate_digest_cases.py',
                     'prompt_portfolio_selection_repo.py', 'prompt_portfolio_selection_compile_originals.py',
                     'prompt_local_shadow_encoding_dependencies.py', 'prompt_local_shadow_encoding_dependency_custody.py',
                     'intuition_request_admission_dependencies.py', 'intuition_request_admission_oracle.py',
                     'test_network_host_abi.py'):
            track(report, HERE / name)
        current_rustc, env = compiler(rustc, work, report)
        before_toolchain = original_toolchain_snapshot(
            current_rustc, 'x86_64-unknown-linux-gnu', report, record_inputs=True)
        before_path = work / 'original-toolchain-before.json'
        before_path.write_text(json.dumps(before_toolchain, sort_keys=True, indent=2) + '\n')
        report['original_toolchain'] = dict(before=track(report, before_path), unchanged=False)
        original, lock, manifest = frozen_sources(work, report)
        dependency = work / 'dependency-authority'
        dependency.mkdir()
        lock_path = dependency / 'original_Cargo.lock'
        lock_path.write_bytes(lock)
        sha2, deps = prepare_sha2(
            work, current_rustc, 'x86_64-unknown-linux-gnu', dependency,
            {'original_cargo_lock': track(report, lock_path), 'sha2_packages': manifest['sha2_packages']},
            report, original_lock_sha256=frozen.frozen.LOCK_SHA)
        assert report['new_cargo_commands'] == 0 and report['sha2_dependency_mode'] == 'verified-custody'
        corpus = write_corpus(work / 'corpus')
        report['corpus'] = corpus
        assert corpus['case_count'] == 38822
        input_path = Path(corpus['input']['path'])
        track(report, input_path)
        track(report, Path(corpus['rows']['path']))
        builds = work / 'builds'
        builds.mkdir()
        profiles, outputs = {}, {}
        for name, opt, checks in [('checked', '0', 'yes'), ('optimized', '2', 'no')]:
            types = builds / ('libtypes-' + name + '.rlib')
            binary = builds / ('anchor-' + name)
            common = [current_rustc, '--edition=2024', '-C', 'opt-level=' + opt,
                      '-C', 'overflow-checks=' + checks, '-L', 'dependency=' + str(deps)]
            command(common + ['--crate-name', 'codex_hepta_types', '--crate-type', 'rlib',
                              original / 'types/src/lib.rs', '--extern', 'sha2=' + str(sha2), '-o', types],
                    work, 'original-types-' + name, report, env, 300)
            command(common + ['--crate-name', 'control_journal_anchor_original', original / 'main.rs',
                              '--extern', 'codex_hepta_types=' + str(types), '-o', binary],
                    work, 'original-anchor-' + name, report, env, 300)
            outputs[name] = command([binary], work, 'original-results-' + name, report, env, 60, stdin=input_path)
            profiles[name] = dict(binary=track(report, binary), types=track(report, types),
                                  output=track(report, outputs[name]), opt_level=opt, overflow_checks=checks)
        assert outputs['checked'].read_bytes() == outputs['optimized'].read_bytes()
        report['original_profiles'] = profiles
        report['profiles_equal'] = True
        expected = outputs['checked']
        requests = work / 'original-requests.bin'
        results = work / 'original-results.bin'
        statuses, modes = Counter(), Counter()
        count = 0
        with requests.open('xb') as request_stream, results.open('xb') as result_stream:
            for raw in records(outputs['checked']):
                assert len(raw) == 656 and struct.unpack_from('<Q', raw, 0)[0] == 208
                assert struct.unpack_from('<Q', raw, 216)[0] == 432
                source, result = raw[8:216], raw[224:656]
                assert result[224:432] == source and struct.unpack_from('<Q', result, 0)[0] == 1
                request_stream.write(struct.pack('<Q', 208) + source)
                result_stream.write(struct.pack('<Q', 432) + result)
                modes[str(struct.unpack_from('<Q', source, 8)[0])] += 1
                statuses[str(struct.unpack_from('<Q', result, 16)[0])] += 1
                count += 1
        assert count == 38822 and set(map(int, statuses)) == set(range(4)) and set(map(int, modes)) == set(range(4))
        report['journal_original_materialization']['store_source_preserved_but_not_executed'] = False
        report.update(original_anchor_passed=True, original_case_count=count,
                      status_counts=dict(statuses), mode_counts=dict(modes),
                      requests=track(report, requests), results=track(report, results),
                      original_anchor_functions_executed=True, original_cas_state_unchanged_on_error=True)
    except BaseException as error:
        failure = error
        report.update(original_anchor_passed=False,
                      original_anchor_failure=dict(error=repr(error), traceback=traceback.format_exc()))
    finally:
        final_errors = []
        if before_toolchain is not None:
            try:
                after = original_toolchain_snapshot(
                    current_rustc, 'x86_64-unknown-linux-gnu', report, record_inputs=False)
                after_path = work / 'original-toolchain-after.json'
                after_path.write_text(json.dumps(after, sort_keys=True, indent=2) + '\n')
                report['original_toolchain'].update(after=track(report, after_path), unchanged=before_toolchain == after)
                assert after == before_toolchain
            except BaseException as error:
                failure = failure or error
                final_errors.append(dict(stage='toolchain', error=repr(error), traceback=traceback.format_exc()))
        try:
            assert recheck_inputs(report)
        except BaseException as error:
            failure = failure or error
            final_errors.append(dict(stage='inputs', error=repr(error), traceback=traceback.format_exc()))
        report['original_anchor_final_guards_passed'] = before_toolchain is not None and not final_errors
        if final_errors:
            report.update(original_anchor_passed=False, original_anchor_final_errors=final_errors)
        (work / 'original-anchor-report.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    if failure is not None:
        raise failure
    return input_path, expected
