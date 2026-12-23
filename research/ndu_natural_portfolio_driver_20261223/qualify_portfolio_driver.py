"""Prospective standard-library driver qualification, never natural outcomes."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch

import portfolio_driver as driver
from portfolio_driver_gate import verify_complete
from portfolio_driver_inputs import validate_process
from portfolio_driver_sources import (FORBIDDEN, RESEARCH, ROOT, activate, admit, bootstrap,
    digest, need, postcheck, sha)
from portfolio_fixture import altered, file_descriptor, fixture, replay_graph_words, write


def inventory(root):
    result = {}; total = 0; directories = 0
    def onerror(error):
        raise error
    def remember(path):
        nonlocal total
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raw = os.readlink(path).encode('utf-8')
            row = dict(kind='symlink-target-utf8', bytes=len(raw), sha256=sha(raw), target_utf8=raw.decode('utf-8'))
        else:
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Regular synthetic original or preserved symlink word')
            raw = path.read_bytes()
            need(len(raw) == info.st_size, 'Complete qualification original')
            row = dict(kind='regular', bytes=len(raw), sha256=sha(raw))
        total += len(raw); result[path.relative_to(root).as_posix()] = row
        need(len(result) <= 4096 and total <= 512 * 1024**2, 'Whole qualification retention cap')
    for base, dirs, names in os.walk(root, followlinks=False, onerror=onerror):
        directories += 1
        need(directories <= 4096, 'Bounded complete synthetic evidence directories')
        for name in dirs:
            path = Path(base) / name
            if path.is_symlink():
                remember(path)
            else:
                need(stat.S_ISDIR(path.lstat().st_mode), 'Ordinary evidence directory')
        for name in names:
            remember(Path(base) / name)
    return result


def checks(root, core_root, closure, old, words, old_words, modules, rows, io):
    def passed(name, **scope):
        rows.append(dict(case=name, passed=True, **scope))
    rejection_count = 0
    def rejected(call):
        nonlocal rejection_count
        try:
            call()
        except (ValueError, OSError) as error:
            rejection_count += 1
            full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False).format()).encode()
            write(root / 'expected_rejections' / ('case_%02d.txt' % rejection_count), full)
            return
        raise AssertionError('Malformed synthetic interface was accepted')
    args, spec, helper_words, _audit, _files = fixture(root / 'fixture', core_root, closure, old, old_words, modules)
    core_instance = id(modules['source'].typed)
    seen = []
    original_adapter = modules['solver_adapter'].from_posterior
    def observed(model, math):
        seen.append(model.cohort.source_bindings[0].batch_prefix)
        return original_adapter(model, math)
    with patch.object(modules['solver_adapter'], 'from_posterior', observed):
        result = driver.run(args)
    need(result['passed'] is True, 'The sole fresh complete five-graph arithmetic run succeeds')
    complete = verify_complete(args.output, closure, args.inputs_sha256, 0)
    write(root / 'COMPLETE_GATE.json', io.canonical(complete))
    need(complete['training_graphs'] == 5 and complete['fixed_results'] == 10
         and seen == list(driver.TRAIN_PREFIXES)
         and [row['checkpoint_index'] for row in result['graphs']] == [0, 1, 2, 3, 4],
         'Every fixed training proposal, no evaluation optimization or retained-model substitution')
    need(io.parse((args.output / 'CHECKPOINT_BINDING.json').read_bytes())['retained_checkpoint_index'] == 3,
         'Rejected proposal4 is still one of the five graphs')
    passed('complete_old_seven_batch_binding_five_fixed_training_graphs_ten_results_and_single_type_instance',
           actual_fresh_synthetic_solver=True, original_native_process_control_mocked=True)
    need(id(modules['source'].typed) == core_instance and not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
         'One original posterior-owned type and no ML implementation')
    passed('all_graphs_keep_full_physical_laws_metric_differences_CE_enclosures_and_public_only_actor_keys',
           complete_gate_checks_saved_arithmetic=True, independent_solver_implementation=False)
    bad = SimpleNamespace(**{**vars(args), 'inputs_sha256': '0' * 64, 'output': root / 'bad_spec'})
    rejected(lambda: driver.run(bad))
    need(not bad.output.exists(), 'Bad externally fixed specification rejects before mkdir')
    bad = SimpleNamespace(**{**vars(args), 'source_manifest_sha256': '0' * 64, 'output': root / 'bad_source'})
    failed = driver.run(bad)
    need(failed['passed'] is False and failed['progress']['graphs_completed'] == 0
         and (bad.output / 'FAILURE_00_TRACEBACK.txt').exists(), 'Wrong source pin preserves its failed prefix')
    rejected(lambda: verify_complete(bad.output, closure, args.inputs_sha256, 0))
    passed('external_input_and_source_pins_reject_before_graph_work_with_original_failure_prefix')
    receipt = io.parse(Path(spec['process']['path']).read_bytes())
    stdout = io.parse(Path(spec['stdout']['path']).read_bytes())
    logs = {key: Path(spec[key]['path']).read_bytes() for key in ('stdout', 'stderr')}
    for field, changed in (('returncode', True), ('returncode', 1), ('source_manifest_sha256', '0' * 64)):
        candidate = deepcopy(receipt); candidate[field] = changed
        rejected(lambda candidate=candidate: validate_process(spec, candidate, stdout, logs))
    changed_logs = dict(logs, stdout=logs['stdout'] + b'\n')
    rejected(lambda: validate_process(spec, receipt, stdout, changed_logs))
    passed('exact_original_process_schema_rejects_bool_nonzero_wrong_source_and_changed_complete_log')
    for key in ('posterior_manifest', 'posterior_result', 'posterior_terminal'):
        candidate, _value = altered(args, spec, root / ('bad_' + key), io,
                                   mutate=lambda item, key=key: item[key].update(sha256='0' * 64))
        failed = driver.run(candidate)
        need(failed['passed'] is False and failed['progress']['graphs_completed'] == 0,
             'Externally pinned original posterior identities precede graph work')
        rejected(lambda candidate=candidate: verify_complete(candidate.output, closure, candidate.inputs_sha256, 0))
    passed('all_three_external_posterior_manifest_result_terminal_seals_reject_before_reconstruction')
    before = inventory(Path(spec['posterior_root']))
    inside = SimpleNamespace(**{**vars(args), 'output': Path(spec['posterior_root']) / 'new_result'})
    rejected(lambda: driver.run(inside))
    rejected(lambda: driver.run(args))
    link = root / 'symlink_parent'
    link.symlink_to(root, target_is_directory=True)
    rejected(lambda: driver.run(SimpleNamespace(**{**vars(args), 'output': link / 'forbidden_new_result'})))
    need(before == inventory(Path(spec['posterior_root'])) and not inside.output.exists()
         and not (root / 'forbidden_new_result').exists(), 'No preflight mutation of original evidence')
    passed('output_inside_original_existing_or_parent_symlink_rejects_before_any_mkdir')
    original_write = io.PrivateOutput.write
    marker = 'SYNTHETIC_PORTFOLIO_COMPLETE_EXCEPTION_' * 700
    def interrupted(self, name, raw, cap=1048576):
        if name == 'graphs/graph_00/BASELINE.private.json':
            raise ExceptionGroup('synthetic portfolio interruption', [ValueError(marker), RuntimeError('final child')])
        return original_write(self, name, raw, cap)
    out = root / 'interrupted'
    with patch.object(io.PrivateOutput, 'write', interrupted):
        failed = driver.run(SimpleNamespace(**{**vars(args), 'output': out}))
    need(failed['passed'] is False and failed['progress']['original_trees_preserved'] == 8
         and failed['progress']['posterior_graphs_reconstructed'] == 1
         and failed['progress']['solver_results_preserved'] == 0, 'Complete interrupted prefix counters')
    trace = (out / 'FAILURE_00_TRACEBACK.txt').read_text()
    need(marker in trace and 'final child' in trace and len(trace) > 16384
         and (out / 'graphs/graph_00/ORIGINAL_TREES.private.json').exists()
         and (out / 'graphs/graph_00/SOLVER_MODEL.private.json').exists(), 'Full trace and all preceding originals preserved')
    rejected(lambda: verify_complete(out, closure, args.inputs_sha256, 0))
    passed('full_long_exception_group_and_complete_first_graph_input_prefix_survive_failure')
    replay = replay_graph_words(args.output, result['graphs'], io)
    original_audit = Path(spec['audit']['path']).read_bytes()
    mutable = root / 'mutable_audit.original.json'
    write(mutable, original_audit)
    candidate, _value = altered(args, spec, root / 'post_mutation', io,
        mutate=lambda item: item.update(audit=file_descriptor(mutable, io)))
    def mutate_after(*values):
        saved = replay(*values)
        mutable.write_bytes(original_audit + b'\n')
        return saved
    with patch.object(driver, 'solve_five', mutate_after):
        failed = driver.run(candidate)
    need(failed['passed'] is False and failed['progress']['graphs_completed'] == 5
         and any(row['stage'] == 'final-original-process-and-complete-posterior-gate' for row in failed['failures'])
         and (candidate.output / 'original/audit.original').read_bytes() == original_audit,
         'Changed original is rejected and exact before bytes remain')
    rejected(lambda: verify_complete(candidate.output, closure, candidate.inputs_sha256, 0))
    passed('post_run_original_mutation_rejects_with_before_bytes_and_full_failed_prefix',
           graph_arithmetic_replaced_by_explicit_retained_synthetic_words=True)
    original_json = io.PrivateOutput.json
    def terminal_failure(self, name, value, cap=1048576):
        item = original_json(self, name, value, cap)
        if name == 'TERMINAL.private.json':
            raise OSError('synthetic failure after complete success terminal bytes')
        return item
    candidate = SimpleNamespace(**{**vars(args), 'output': root / 'late_finalization_failure'})
    with patch.object(driver, 'solve_five', replay), patch.object(io.PrivateOutput, 'json', terminal_failure):
        failed = driver.run(candidate)
    need(failed['passed'] is False and failed['finalization_complete'] is False
         and io.parse((candidate.output / 'TERMINAL.private.json').read_bytes())['passed'] is True
         and (candidate.output / 'FINALIZATION_FAILURE.private.json').exists()
         and (candidate.output / 'FAILED_OUTPUT_INVENTORY.private.json').exists(),
         'False override defeats a retained complete success marker after late failure')
    rejected(lambda: verify_complete(candidate.output, closure, candidate.inputs_sha256, 0))
    passed('late_finalization_failure_overrides_preserved_true_terminal_and_records_all_actual_files',
           graph_arithmetic_replaced_by_explicit_retained_synthetic_words=True)
    extra = root / 'untracked_copy'
    shutil.copytree(args.output, extra)
    write(extra / 'untracked-prefix.bin', b'preserved synthetic extra')
    rejected(lambda: verify_complete(extra, closure, args.inputs_sha256, 0))
    for exit_code in (True, 1, -1):
        rejected(lambda exit_code=exit_code: verify_complete(args.output, closure, args.inputs_sha256, exit_code))
    rejected(lambda: verify_complete(args.output, closure, '0' * 64, 0))
    passed('whole_output_gate_rejects_extra_prefix_bool_or_failed_exit_and_wrong_specification_pin')
    from portfolio_driver_gate import interval, policy_rows, projection_metrics
    model = io.parse((args.output / 'graphs/graph_00/SOLVER_MODEL.private.json').read_bytes())
    baseline = io.parse((args.output / 'graphs/graph_00/BASELINE.private.json').read_bytes())
    changed_projection = deepcopy(baseline['projection'])
    changed_projection['metrics']['fee'] = ['0', '1']
    rejected(lambda: projection_metrics(changed_projection, model))
    changed_policy = deepcopy(baseline['policy']); changed_policy['rows'][0][1][0] = True
    rejected(lambda: policy_rows(changed_policy, model, result['graphs'][0]['model_identity']))
    rejected(lambda: interval([['1', '1'], ['0', '1']]))
    rejected(lambda: interval([['0', '2'], ['1', '1']]))
    passed('saved_terminal_metric_arithmetic_count_types_and_exact_interval_encoding_reject_tampering')
    for name, raw in helper_words.items():
        need(old.read_file(old.READER / name)[0] == raw, 'Fixture helper source remains byte-identical')
    need(id(modules['source'].typed) == core_instance and modules['constructor'].typed is modules['source'].typed
         and not any(name.split('.')[0] in FORBIDDEN for name in sys.modules), 'No ML, generator or duplicate typed core')
    passed('all_helper_sources_and_unique_posterior_owned_types_unchanged_with_stdlib_only_scope')
    need(len(rows) == 12, 'Exact prospective qualification case count')
    return dict(expected_rejections=rejection_count, fresh_complete_synthetic_solves=1,
                explicitly_replayed_graph_control_cases=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--core-snapshot', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args()
    root, core_root = args.output.absolute(), args.core_snapshot.absolute()
    need(root.resolve() == root and not root.exists() and not root.is_symlink()
         and not root.is_relative_to(RESEARCH) and not root.is_relative_to(core_root)
         and core_root.resolve() == core_root and core_root.is_dir(), 'New private qualification directory outside all originals')
    need(digest(args.source_manifest_sha256), 'Externally fixed prospective qualifier closure')
    old, io, _bootstrap = bootstrap()
    words, identities, paths, old_words, _manifests = admit(args.source_manifest_sha256, old)
    snapshot_raw, snapshot_id = io.read_original(core_root / 'SOURCE_ONLY_SNAPSHOT.json', 65536)
    need(snapshot_id['sha256'] == 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64',
         'The existing 21 producer files are fixture bytes, never imported')
    snapshot = io.parse(snapshot_raw)
    raw_source = {'SOURCE_ONLY_SNAPSHOT.json': snapshot_raw}
    original_ids = {'SOURCE_ONLY_SNAPSHOT.json': snapshot_id}
    original_paths = {'SOURCE_ONLY_SNAPSHOT.json': core_root / 'SOURCE_ONLY_SNAPSHOT.json'}
    for name, expected in snapshot['files'].items():
        raw, identity = io.read_original(core_root / 'source' / name, 262144)
        need({key: identity[key] for key in ('bytes', 'sha256')} == expected, 'Complete frozen source-only fixture identity')
        raw_source['source/' + name] = raw
        original_ids['source/' + name] = identity
        original_paths['source/' + name] = core_root / 'source' / name
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    started = time.monotonic_ns(); rows = []; failure = None; counters = None
    for name, raw in words.items():
        write(root / 'source_snapshot' / name, raw)
    for name, raw in raw_source.items():
        write(root / 'generator_source_bytes_only' / name, raw)
    write(root / 'SOURCE_IDENTITIES_BEFORE.json', io.canonical(identities))
    write(root / 'GENERATOR_SOURCE_IDENTITIES_BEFORE.json', io.canonical(original_ids))
    result = dict(schema='fixed-generator-original-portfolio-driver-qualification-v1', passed=False,
        source_manifest_sha256=args.source_manifest_sha256, checks=rows,
        real_natural_bank_or_outcomes_read=False, producer_or_ML_executed=False,
        old_science_audit_and_native_process_control_mocked=True,
        actual_old_bundle_posterior_and_new_solver_and_full_output_gate_executed=True,
        independent_optimizer_implementation=False, actual_run_authorization_implied=False)
    try:
        modules = activate(old, old_words, words)
        counters = checks(root, core_root, args.source_manifest_sha256, old, words, old_words, modules, rows, io)
    except BaseException as error:
        failure = dict(type=type(error).__name__, message=str(error))
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        write(root / 'QUALIFICATION_FAILURE_TRACEBACK.txt', full); sys.stderr.write(full.decode())
    try:
        after = postcheck(old, paths, identities)
        write(root / 'SOURCE_IDENTITIES_AFTER.json', io.canonical(after))
        actual = {name: io.read_original(path, 262144)[1] for name, path in original_paths.items()}
        write(root / 'GENERATOR_SOURCE_IDENTITIES_AFTER.json', io.canonical(actual))
        need(actual == original_ids, 'All source-only fixture input words and stat identities unchanged')
    except BaseException as error:
        result['postcheck_error'] = dict(type=type(error).__name__, message=str(error))
        failure = failure or result['postcheck_error']
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False).format()).encode()
        write(root / 'SOURCE_POSTCHECK_FAILURE_TRACEBACK.txt', full); sys.stderr.write(full.decode())
    result.update(passed=failure is None, error=failure, checks_completed=len(rows), counters=counters,
                  wall_nanoseconds=time.monotonic_ns() - started, requires_actual_successful_process_exit=True)
    listing = inventory(root)
    manifest = io.canonical(dict(schema='fixed-generator-portfolio-driver-synthetic-files-v1', files=listing,
        all_existing_regular_and_symlink_originals_accounted_for=True))
    write(root / 'FILE_MANIFEST.json', manifest)
    result.update(original_files=len(listing), original_bytes=sum(item['bytes'] for item in listing.values()),
        file_manifest=dict(bytes=len(manifest), sha256=sha(manifest)))
    write(root / 'QUALIFICATION.json', io.canonical(result))
    print(__import__('json').dumps({key: result[key] for key in ('passed', 'checks_completed', 'wall_nanoseconds')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
