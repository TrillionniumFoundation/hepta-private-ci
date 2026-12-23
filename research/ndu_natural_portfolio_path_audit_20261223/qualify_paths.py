"""Prospective hand-algebra and malformed-record qualification, stdlib only."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import stat
import sys
import time
import traceback
from unittest.mock import patch

sys.dont_write_bytecode = True

from path_audit import audit_projection
from path_audit_io import Output, ROOT, read_original, read_sources
from path_audit_model import canonical, need, parse, read_model, sha
from path_fixture import fixture

FORBIDDEN = {'solver', 'solver_types', 'solver_adapter', 'posterior_constructor',
             'torch', 'numpy', 'scipy', 'mpmath', 'neural_media_model', 'neural_media_codecs'}


def write(root, name, raw):
    path = root / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve() == path.parent and type(raw) is bytes, 'Private ordinary qualification path')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        need(stream.write(raw) == len(raw), 'Complete synthetic evidence')
        stream.flush()
        os.fsync(stream.fileno())


def checks(root, rows, counters):
    data = fixture()
    model = read_model(data['raw'], data['model_sha256'], allow_synthetic=True)
    write(root, 'fixture/MODEL.json', data['raw'])
    for role in ('baseline', 'candidate'):
        write(root, 'fixture/' + role + '_policy.json', canonical(data[role + '_policy']))
        write(root, 'fixture/' + role + '_projection.json', canonical(data[role + '_projection']))
    write(root, 'fixture/SCOPE.json', canonical({key: data[key] for key in
        ('expected_terminal_paths', 'expected_conditional_atoms', 'expected_terminal_sources',
         'hand_baseline_child_mass', 'hand_candidate_child_mass', 'candidate_intentionally_not_claimed_optimal',
         'hidden_source_trajectory_claimed', 'original_outer_audit_or_native_execution_mocked_or_absent')}))

    def passed(name):
        rows.append(dict(case=name, passed=True))
        write(root, 'checks/%02d.json' % len(rows), canonical(rows[-1]))

    rejected_count = 0
    def rejected(name, value, call, message=None):
        nonlocal rejected_count
        raw = value if type(value) is bytes else canonical(value)
        write(root, 'rejected/' + name + '.input', raw)
        try:
            call()
        except ValueError as error:
            if message is not None:
                need(message in str(error), 'Expected the designated rejection, not an earlier unrelated guard')
            full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
                max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
            write(root, 'rejected/' + name + '.trace.txt', full)
            rejected_count += 1
            counters['rejected_inputs'] = rejected_count
            return
        raise AssertionError('Malformed fixture accepted: ' + name)

    first = audit_projection(model, data['baseline_policy'], data['baseline_projection'], baseline=True)
    need(first['complete_terminal_paths'] == 146 and first['conditional_atoms_covered'] == 27
         and first['terminal_sources'] == 11
         and dict(first['recomputed_projection']['state_mass'])[data['state_ids']['child']] == ['23', '48'],
         'Independent hand calculation for shared child and every source terminal')
    write(root, 'BASELINE_PATHS.json', canonical(first))
    passed('hand_baseline_146_complete_paths_and_shared_child_23_over_48')
    second = audit_projection(model, data['candidate_policy'], data['candidate_projection'], baseline=False)
    need(second['complete_terminal_paths'] == 146
         and dict(second['recomputed_projection']['state_mass'])[data['state_ids']['child']] == ['1', '4'],
         'Second hand-computed public policy, with no optimizer claim')
    write(root, 'CANDIDATE_PATHS.json', canonical(second))
    passed('hand_candidate_146_paths_and_shared_child_one_quarter')
    changed = deepcopy(data['baseline_policy'])
    next(row for row in changed['rows'] if row[0] == data['state_ids']['left'])[1][:2] = [11, 2]
    rejected('legal_policy_same_terminal_law', changed,
        lambda: audit_projection(model, changed, data['baseline_projection'], baseline=False), 'occupancy')
    passed('legal_policy_change_preserving_leaf_law_still_rejects_wrong_occupancy')
    changed = deepcopy(data['baseline_projection'])
    next(row for row in changed['state_mass'] if row[0] == data['state_ids']['child'])[1] = ['1', '2']
    rejected('state_mass', changed,
        lambda: audit_projection(model, data['baseline_policy'], changed, baseline=True), 'state_mass')
    passed('changed_public_state_visit_mass_rejected')
    changed = deepcopy(data['baseline_projection'])
    for row in changed['occupancy']:
        if row[0] == data['state_ids']['left'] and row[1] in ('text', 'image'):
            row[2] = ['11', '48'] if row[1] == 'text' else ['1', '24']
    rejected('occupancy', changed,
        lambda: audit_projection(model, data['baseline_policy'], changed, baseline=True), 'occupancy')
    passed('normalized_but_wrong_action_occupancy_rejected')
    changed = deepcopy(data['baseline_projection'])
    for row in changed['terminal_mass']:
        if row[0] == 'left-root-stop':
            row[1] = ['1', '2']
        if row[0] == 'right-root-stop':
            row[1] = ['1', '48']
    rejected('terminal_mass', changed,
        lambda: audit_projection(model, data['baseline_policy'], changed, baseline=True), 'terminal_mass')
    passed('terminal_source_swap_with_same_aggregate_metrics_rejected')
    for label in ('bool', 'missing', 'unknown'):
        changed = deepcopy(data['baseline_policy'])
        if label == 'bool':
            changed['rows'][0][1][0] = True
        elif label == 'missing':
            changed['rows'].pop()
        else:
            changed['rows'][0][0] = '0' * 64
        rejected('policy_' + label, changed,
            lambda changed=changed: audit_projection(model, changed, data['baseline_projection'], baseline=False))
    passed('boolean_missing_and_unknown_policy_rows_rejected')
    for label in ('kernel_sum', 'unknown_action', 'cycle'):
        changed = deepcopy(data['model'])
        row = next(row for row in changed['kernels'] if row['action'] == 'text'
                   and row['state_id'] == data['state_ids']['left'])
        if label == 'kernel_sum':
            row['atoms'][1]['mass'] = ['1', '3']
        elif label == 'unknown_action':
            row['action'] = 'unregistered'
        else:
            row['atoms'][0]['successor'] = data['state_ids']['left']
        raw = canonical(changed)
        rejected(label, raw, lambda raw=raw: read_model(raw, sha(raw), allow_synthetic=True))
    passed('incomplete_probability_unknown_action_and_budget_cycle_rejected')
    changed = deepcopy(data['baseline_projection'])
    next(row for row in changed['terminal_mass'] if row[0] == 'left-root-stop')[1] = ['2', '96']
    rejected('noncanonical_fraction', changed,
        lambda: audit_projection(model, data['baseline_policy'], changed, baseline=True))
    duplicate = b'{"profile":"first","profile":"second"}'
    rejected('duplicate_json', duplicate, lambda: parse(duplicate, 65536))
    floating = b'{"number":1.0}'
    rejected('float_json', floating, lambda: parse(floating, 65536))
    passed('noncanonical_fraction_duplicate_json_and_float_json_rejected')
    rejected('wrong_external_sha', data['raw'], lambda: read_model(data['raw'], '0' * 64, allow_synthetic=True))
    passed('whole_external_model_sha_mismatch_rejected_before_arithmetic')
    for label in ('fee', 'phase_compute'):
        changed = deepcopy(data['baseline_projection'])
        if label == 'fee':
            changed['metrics']['fee'] = ['0', '1']
        else:
            changed['metrics']['phase_compute_in_fee'] = True
        rejected('metric_' + label, changed,
            lambda changed=changed: audit_projection(model, data['baseline_policy'], changed, baseline=True))
    passed('saved_fee_and_phase_cost_scope_tampering_rejected')
    rejected('synthetic_is_not_natural', data['raw'], lambda: read_model(data['raw'], data['model_sha256']))
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules), 'No solver or scientific implementation imported')
    passed('synthetic_profile_cannot_be_admitted_as_actual_natural_graph')
    original_root = root / 'io_originals'
    original_root.mkdir(mode=0o700)
    write(root, 'io_originals/original.bin', b'first original bytes')
    rejected('output_inside_original', {'path': 'inside synthetic original'},
             lambda: Output(original_root / 'forbidden', (original_root,)))
    need(not (original_root / 'forbidden').exists(), 'Output rejected before mkdir')
    output = Output(root / 'io_success', (original_root,))
    output.write('kept.bin', b'unchanged')
    rejected('changed_duplicate', b'new bytes', lambda: output.write('kept.bin', b'new bytes'))
    need((output.root / 'kept.bin').read_bytes() == b'unchanged', 'Create-only original preserved')
    passed('output_overlap_and_changed_duplicate_reject_without_mutation')
    original = original_root / 'original.bin'
    before, identity = read_original(original, 65536)
    write(root, 'io_before_copy.bin', before)
    original.write_bytes(b'changed fixture bytes')
    rejected('changed_original_sha', b'changed fixture bytes',
             lambda: read_original(original, 65536, identity))
    passed('complete_input_identity_mutation_rejected')
    output = Output(root / 'io_fsync_failure', (original_root,))
    try:
        with patch('path_audit_io.os.fsync', side_effect=OSError('synthetic fsync failure')):
            output.write('prefix.bin', b'complete bytes before failed fsync')
    except OSError as error:
        full = ''.join(traceback.TracebackException.from_exception(error).format()).encode()
        write(root, 'io_fsync_failure.original.trace.txt', full)
    else:
        raise AssertionError('Expected fsync failure')
    need((output.root / 'prefix.bin').read_bytes() == b'complete bytes before failed fsync'
         and output.attempts['prefix.bin']['complete'] is False, 'Failed durability retains exact actual prefix')
    rejected('partial_finalization', output.inventory(), lambda: output.finish(True))
    passed('fsync_failure_prefix_is_kept_and_cannot_pass_complete_finalization')
    need(len(rows) == 15, 'Exact prospective qualification case count')
    return rows, rejected_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args()
    words, before = read_sources(args.source_manifest_sha256)
    root = args.output.absolute()
    need(root.resolve() == root and not root.exists() and not root.is_symlink()
         and not root.is_relative_to(ROOT), 'New canonical private qualification directory')
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    started = time.monotonic_ns()
    for name, raw in words.items():
        write(root, 'source/' + name, raw)
    write(root, 'SOURCE_IDENTITIES_BEFORE.json', canonical(before))
    rows, rejected_count, error_record = [], 0, None
    counters = {'rejected_inputs': 0}
    try:
        rows, rejected_count = checks(root, rows, counters)
    except BaseException as error:
        error_record = dict(type=type(error).__name__, message=str(error))
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        write(root, 'QUALIFICATION_FAILURE.txt', full)
        sys.stderr.write(full.decode())
    try:
        after_words, after = read_sources(args.source_manifest_sha256)
        need(after_words == words and after == before, 'All source words and identities unchanged')
        write(root, 'SOURCE_IDENTITIES_AFTER.json', canonical(after))
    except BaseException as error:
        error_record = error_record or dict(type=type(error).__name__, message=str(error))
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False).format()).encode()
        write(root, 'SOURCE_POSTCHECK_FAILURE.txt', full)
        sys.stderr.write(full.decode())
    listing, total, directory_count = {}, 0, 0
    def onerror(error):
        raise error
    for base, directories, names in os.walk(root, followlinks=False, onerror=onerror):
        directory_count += 1
        need(directory_count <= 512, 'Bounded complete qualification directory enumeration')
        need(all(stat.S_ISDIR((Path(base) / name).lstat().st_mode) for name in directories), 'No unrecorded directory symlink')
        for name in names:
            path = Path(base) / name
            raw, identity = read_original(path, 16 * 1024**2)
            listing[path.relative_to(root).as_posix()] = dict(bytes=len(raw), sha256=identity['sha256'])
            total += len(raw)
            need(len(listing) <= 512 and total <= 32 * 1024**2, 'Complete prospective qualification retention bound')
    manifest = canonical(dict(schema='independent-public-path-qualification-files-v1', files=listing))
    write(root, 'FILE_MANIFEST.json', manifest)
    result = dict(schema='independent-public-path-qualification-v1', passed=error_record is None,
        source_manifest_sha256=args.source_manifest_sha256, cases=rows, completed_cases=len(rows),
        rejected_inputs=counters['rejected_inputs'], error=error_record, original_files=len(listing), original_bytes=total,
        file_manifest=dict(bytes=len(manifest), sha256=sha(manifest)),
        wall_nanoseconds=time.monotonic_ns() - started, actual_exit0_and_complete_outer_originals_required=True,
        actual_natural_data_or_outcomes_read=False, solver_or_ML_executed=False,
        original_artifact_gate_executed=False, hand_fixture_only=True)
    write(root, 'QUALIFICATION.json', canonical(result))
    print(__import__('json').dumps({key: result[key] for key in ('passed', 'completed_cases', 'rejected_inputs')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
