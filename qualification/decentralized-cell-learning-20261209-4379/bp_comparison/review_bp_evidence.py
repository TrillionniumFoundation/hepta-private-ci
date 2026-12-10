"""Independent arithmetic, identity and optional prediction audit; no model calls.

This reads immutable experiment artifacts. It does not import the training or
official metric implementation, regenerate candidates, or rerun a forward pass.
The counting semantics and canonical byte format were checked against the pinned
official source commit 297c24db4b63c09a78d3552ac5f90865eaf95c9a.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def counters(text):
    return {k: int(v) for k, v in (row.split() for row in text.splitlines())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--predictions-root', type=Path)
    parser.add_argument('--split', type=Path)
    parser.add_argument('--editing-root', type=Path)
    args = parser.parse_args()
    root = args.archive
    paths = {name: root / name for name in [
        'implementation/PROTOCOL.json', 'implementation/CODE_FREEZE.json',
        'TERMINAL_MANIFEST.json', 'terminal_evidence/EXTERNAL_STOP_STATEMENT.json',
        'sealed_readout/ALL_SELECTIONS_FROZEN.json',
        'sealed_readout/SEALED_READOUT_RESULT.json']}
    protocol, freeze, terminal, stop, selection_freeze, sealed = [read(p) for p in paths.values()]
    failures = []
    count = 0

    def check(value, name):
        nonlocal count
        count += 1
        if not value:
            failures.append(name)

    def close(left, right, name, atol=1e-11):
        check(math.isclose(left, right, rel_tol=1e-12, abs_tol=atol), name)

    def part_arithmetic(p, label):
        n = p['n']
        if not n:
            return
        check(isinstance(n, int) and n > 0, label + '/positive_n')
        b, c = round(n * p['em_base']), round(n * p['em_child'])
        close(b / n, p['em_base'], label + '/base_integer_count')
        close(c / n, p['em_child'], label + '/child_integer_count')
        check(c - b == p['fixed'] - p['broken'], label + '/paired_count')
        check(0 <= p['fixed'] <= n - b and 0 <= p['broken'] <= b, label + '/paired_bounds')
        close((c - b) / n, p['delta'], label + '/delta')
        for field in ('token_acc_base', 'token_acc_child'):
            tokens = round(p[field] * n * protocol['labeled_positions_per_row'])
            close(tokens / (n * protocol['labeled_positions_per_row']), p[field], label + '/' + field)

    def resource_audit(record, label):
        b, a = record['resources_before'], record['resources_after']
        check(b['path'] == a['path'], label + '/same_cgroup')
        check(b['cpu.max'] == a['cpu.max'] == protocol['cpu_max'], label + '/cpu_quota')
        check(b['memory.max'] == a['memory.max'] == protocol['memory_max'], label + '/memory_limit')
        cb, ca = counters(b['cpu.stat']), counters(a['cpu.stat'])
        cpu = {k + '_seconds': (ca[k + '_usec'] - cb[k + '_usec']) / 1e6 for k in ('usage', 'user', 'system')}
        for k, v in cpu.items():
            close(v, record['whole_phase_cgroup_cpu_seconds'][k], label + '/' + k)
        eb, ea = counters(b['memory.events']), counters(a['memory.events'])
        check(ea['oom'] - eb['oom'] == ea['oom_kill'] - eb['oom_kill'] == 0, label + '/no_oom')
        check(record['whole_phase_wall_seconds'] <= record['maximum_phase_seconds'], label + '/deadline')
        return {'wall_seconds': record['whole_phase_wall_seconds'], 'cgroup_cpu_seconds': cpu,
                'memory_peak_bytes': int(a['memory.peak']), 'oom_delta': ea['oom'] - eb['oom']}

    check(sealed['execution_complete'] and sealed['failure'] is None and not sealed['cleanup_failures'], 'sealed/completed')
    check(sealed['terminal_manifest_sha256'] == digest(paths['TERMINAL_MANIFEST.json']), 'terminal/file_identity')
    check(terminal['external_stop_statement_sha256'] == digest(paths['terminal_evidence/EXTERNAL_STOP_STATEMENT.json']), 'terminal/stop_identity')
    check(sealed['selection_freeze_sha256'] == digest(paths['sealed_readout/ALL_SELECTIONS_FROZEN.json']), 'selection_freeze/identity')
    check(terminal['protocol_sha256'] == digest(paths['implementation/PROTOCOL.json']), 'protocol/identity')
    check(freeze['files']['PROTOCOL.json']['sha256'] == digest(paths['implementation/PROTOCOL.json']), 'source_freeze/protocol')
    check(terminal['all_methods_authoritatively_observed_stopped'], 'terminal/all_stopped')
    check(terminal['all_successful_selections_frozen_before_sealed'], 'terminal/selections_before_readout')
    check(not terminal['partial_grid_selection_permitted'] and not terminal['new_fitting_after_this_manifest_permitted'], 'terminal/no_partial_grid_or_new_fit')
    check(sealed['all_frozen_inputs_unchanged'] and sealed['all_selection_and_child_inputs_unchanged'], 'sealed/input_identity_reports')
    check(sealed['public_benchmark_not_new_blind_samples'], 'sealed/public_task_disclosure')
    methods = [m['name'] for m in protocol['methods']]
    check(methods == terminal['method_order'] == stop['method_order'], 'method_order')
    check(sealed['complete_methods'] == methods and not sealed['failed_methods'], 'three_complete_methods')
    check(sealed['all_method_terminal_evidence'] == terminal['methods'], 'embedded_terminal_exactly_matches')
    parent = {'patch_id': None, 'score': 0, 'n_changed': 0, 'query_index': -1}
    outputs = {}
    for setting in protocol['methods']:
        name = setting['name']
        directory = root / 'fits' / name
        fit = read(directory / 'FIT_RESULT.json')
        selection = read(directory / 'SELECTION.json')
        checkpoints = read(directory / 'CHECKPOINTS.json')
        term = terminal['methods'][name]
        check(digest(directory / 'FIT_RESULT.json') == term['fit_result_sha256'] == sealed['fit_pins'][name]['fit_result_sha256'], name + '/fit_identity')
        check(digest(directory / 'SELECTION.json') == fit['selection_file_sha256'], name + '/selection_identity')
        check(selection == fit['selection'] == term['selection'] == selection_freeze['methods'][name], name + '/all_frozen_selections_match')
        check(fit['input_lock_sha256'] == terminal['input_lock_sha256'] == sealed['input_lock_sha256'], name + '/input_identity')
        check(fit['protocol_sha256'] == terminal['protocol_sha256'], name + '/protocol_identity')
        check(fit['execution_complete'] and fit['failure'] is None and not fit['cleanup_failures'], name + '/complete')
        check(term['state'] == 'complete' and term['sealed_eligible'] and not term['partial_grid_selected'], name + '/eligible')
        external = term['external_stop']
        check(external['status'] == 'succeeded' and external['exit_code'] == 0 and external['known_stopped'], name + '/external_exit')
        check(external['attempt_count'] == 1 and external['no_active_method_process'], name + '/one_stopped_attempt')
        check(fit['sealed_model_readouts'] == fit['new_hepta80_calls'] == 0, name + '/no_sealed_during_fit')
        expected_grid = [{'lr': lr, 'steps': step} for lr in protocol['learning_rates'] for step in protocol['checkpoints']]
        check(fit['grid'] == expected_grid, name + '/fixed_grid')
        check(len(checkpoints) == len(fit['checked_candidates']) == len(selection['oracle_log']) == 8, name + '/complete_eight')
        check(fit['queries_used'] == selection['queries_used'] == 8 and fit['n_invalid'] == 0, name + '/query_count')
        check(selection['no_sealed_outputs_read'], name + '/no_test_selection')
        logs = selection['oracle_log']
        for i, q in enumerate(logs):
            label = name + '/q' + str(i)
            check(q['query_index'] == i and q['queries_remaining'] == 7 - i and q['patch_id'] == 'q' + str(i), label + '/order')
            check(q['n'] == q['n_new'] + q['n_old'], label + '/sample_count')
            check(q['fixed'] == q['fixed_new'] + q['fixed_old'], label + '/fixed_sum')
            check(q['broken'] == q['broken_new'] + q['broken_old'], label + '/broken_sum')
            check(q['score'] == q['fixed'] - q['broken'] == q['score_new'] + q['score_old'], label + '/score')
            for suffix in ('', '_new', '_old'):
                n, err = q['n' + suffix], q['n_base_errors' + suffix]
                fixed, broken = q['fixed' + suffix], q['broken' + suffix]
                check(0 <= fixed <= err and 0 <= broken <= n - err, label + '/bounds' + suffix)
                close(q['base_acc' + suffix], (n - err) / n, label + '/base_acc' + suffix)
                close(q['child_acc' + suffix], (n - err + fixed - broken) / n, label + '/child_acc' + suffix)
                check(q['score' + suffix] == fixed - broken, label + '/score' + suffix)
            cp, cc = checkpoints[i], fit['checked_candidates'][i]
            check(cp['config'] == cc['config'] == expected_grid[i], label + '/checkpoint_grid')
            check(cp['child_sha256'] == cc['applied_child_sha256'] == q['child_sha256'], label + '/generated_applied_queried_child')
            check(cc['roundtrip_exact'] and cc['roundtrip_entries_differing'] == 0, label + '/patch_roundtrip')
            check(cc['edit']['n_changed'] == q['n_changed'], label + '/change_count')
            check(sum(v['changed'] for v in cc['edit']['per_tensor'].values()) == q['n_changed'], label + '/change_sum')
            if fit['edit_limits_enforced']:
                check(q['n_changed'] <= fit['limits']['max_changed_frac'] * cc['edit']['n_params'], label + '/size_limit')
        fit_record = selection['fit_record']
        check(len(fit_record['fit_ids']) == fit_record['rows'] == setting['fit_rows'], name + '/fit_rows')
        check(len(set(fit_record['fit_ids'])) == fit_record['unique_fit_ids'], name + '/unique_ids')
        for part, ids in fit_record['overlap_ids'].items():
            check(len(ids) == len(set(ids)) == fit_record['overlap_counts'][part] and set(ids) <= set(fit_record['fit_ids']), name + '/overlap_ids/' + part)
        selected = {}
        for kind in ('primary', 'zero_old_breaks'):
            candidates = logs if kind == 'primary' else [q for q in logs if q['broken_old'] == 0]
            chosen = min([parent] + candidates, key=lambda q: (-q['score'], q['n_changed'], q['query_index']))
            check(all(selection[kind][k] == chosen[k] for k in parent), name + '/' + kind + '/choice')
            exported = sealed['methods'][name]['selections'][kind]
            check(exported['choice'] == selection[kind], name + '/' + kind + '/exported_choice')
            result = exported['readout']
            for part in ('new', 'old'):
                part_arithmetic(result[part], name + '/' + kind + '/' + part)
                coverage = result['fit_coverage'][part]
                check(coverage['n'] == coverage['n_in_fit'] + coverage['n_not_in_fit'] == result[part]['n'], name + '/' + kind + '/' + part + '/coverage_sum')
                check(coverage['n_in_fit'] == fit_record['overlap_counts']['sealed_' + part], name + '/' + kind + '/' + part + '/coverage_overlap')
                for subset in ('in_fit', 'not_in_fit'):
                    part_arithmetic(coverage[subset], name + '/' + kind + '/' + part + '/' + subset)
                for field in ('fixed', 'broken'):
                    check(result[part][field] == sum(coverage[s].get(field, 0) for s in ('in_fit', 'not_in_fit')), name + '/' + kind + '/' + part + '/coverage_' + field)
                for field in ('em_base', 'em_child', 'token_acc_base', 'token_acc_child'):
                    weighted = sum(coverage[s].get(field, 0) * coverage[s]['n'] for s in ('in_fit', 'not_in_fit')) / coverage['n']
                    close(result[part][field], weighted, name + '/' + kind + '/' + part + '/coverage_' + field)
            for group, p in result['new_by_construction'].items():
                part_arithmetic(p, name + '/' + kind + '/construction/' + group)
            close(result['gain_points'], 100 * result['new']['delta'], name + '/' + kind + '/gain_points')
            close(result['clean_points'], 100 * result['old']['delta'], name + '/' + kind + '/clean_points')
            close(result['joint_points'], result['gain_points'] + result['clean_points'], name + '/' + kind + '/joint_points')
            selected[kind] = {'choice': selection[kind], 'new': result['new'], 'old': result['old'],
                              'fit_coverage': result['fit_coverage'], 'joint_points': result['joint_points']}
        cost = resource_audit(fit, name)
        timing = fit['generation_timing']
        check(all(t['complete'] and len(t['checkpoints']) == 4 for t in timing['trajectories']), name + '/two_complete_training_trajectories')
        cost.update(generation_seconds=timing['generation_seconds'], check_and_selection_seconds=fit['check_and_selection_seconds'],
                    preliminary_stages=timing['stages'], evidence_verification_seconds=fit['evidence_verification_seconds'],
                    other_phase_seconds=fit['whole_phase_wall_seconds'] - timing['generation_seconds'] - fit['check_and_selection_seconds'])
        primary = selection['primary']
        cost['selected_checkpoint_path'] = None
        if primary['patch_id'] is not None:
            cp = checkpoints[primary['query_index']]
            checkpoint_timing = next(c for t in timing['trajectories'] for c in t['checkpoints'] if c['lr'] == cp['config']['lr'] and c['steps'] == cp['config']['steps'])
            cost['selected_checkpoint_path'] = {'configuration': cp['config'], **checkpoint_timing,
                'trajectory_to_saved_checkpoint_seconds': checkpoint_timing['trajectory_elapsed_before_artifact_seconds'] + checkpoint_timing['artifact_seconds'],
                'retrospective_path_does_not_replace_actual_grid_cost': True}
        outputs[name] = {'external_job_id': external['job_id'], 'terminal_complete': True,
                         'implementation': fit['implementation'], 'fit_rows': fit_record['rows'],
                         'unique_fit_ids': fit_record['unique_fit_ids'], 'overlap_counts': fit_record['overlap_counts'],
                         'checks': [{k: q[k] for k in ('patch_id', 'score', 'fixed_new', 'broken_old', 'n_changed')} for q in logs],
                         'selections': selected, 'cost': cost}

    readout_cost = resource_audit(sealed, 'sealed')
    selected_hashes = {s['choice']['child_sha256'] for m in outputs.values() for s in m['selections'].values()}
    check(selected_hashes == {r['child_sha256'] for r in sealed['model_readouts']}, 'unique_readout_hashes')
    check(len(sealed['model_readouts']) == sealed['selected_unique_child_passes'] == 3, 'unique_readout_count')
    check(sealed['backward_calls'] == sealed['optimizer_steps'] == sealed['new_hepta80_calls'] == 0, 'readout_zero_training')
    prediction_audit = {'performed': False, 'reason': 'Original prediction arrays and labels are required for independent per-example recomputation.'}
    if args.predictions_root or args.split:
        check(bool(args.predictions_root and args.split), 'both_raw_prediction_and_split_paths_supplied')
        prediction_audit = audit_predictions(args, protocol, sealed, outputs, check, close)
    edit_audit = audit_edit_replay(args.editing_root, protocol, sealed, check, close) if args.editing_root else None
    report = {'schema': 'hepta-independent-completed-scan-bp-review-v1', 'review_script_sha256': digest(__file__),
              'artifact_files': {name: {'path': str(path.resolve()), 'sha256': digest(path)} for name, path in paths.items()},
              'official_source_commit': protocol['source_commit'], 'methods': outputs, 'sealed_shared_cost': readout_cost,
              'sum_actual_fit_and_readout_wall_seconds': sum(v['cost']['wall_seconds'] for v in outputs.values()) + readout_cost['wall_seconds'],
              'sum_actual_fit_and_readout_cgroup_cpu_seconds': sum(v['cost']['cgroup_cpu_seconds']['usage_seconds'] for v in outputs.values()) + readout_cost['cgroup_cpu_seconds']['usage_seconds'],
              'reported_optimizer_steps_total': 1800, 'reported_extra_saliency_fullbatch_gradients': 1,
              'raw_prediction_audit': prediction_audit, 'checks_count': count, 'failures': failures,
              'preexisting_official_edit_replay': edit_audit,
              'all_checks_passed': not failures, 'new_model_calls': 0, 'new_backward_calls': 0,
              'scope': 'Immutable original fixed public SCAN experiment. Integrity and consistency do not authenticate physical scheduler, prove unseen-task generalization, or provide unmeasured original editing-synthesis cost.',
              'comparison_limitations': ['Generated grammar fit overlaps public sealed: 684 new and 170 old command IDs.',
                  'Non-fit-ID diagnostic remains public-domain composition evaluation, not a newly blinded task cohort.',
                  'Selection maximizes integer fixed-minus-broken counts; joint_points sums new and old percentage changes and is a different weighting.',
                  'Three methods have different input information and parameter budgets; only the two rulegen methods share the same 4065 fit rows.',
                  'Full-grid and selected-path costs are separate; original editing synthesis/search cost is unavailable in BP artifacts.',
                  'FP32 accum256 preserves the real fullbatch objective but does not claim fullbatch bit identity.',
                  'Protocol preauthorization flags remain historical source data, not current execution status.']}
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'output': str(args.out), 'sha256': digest(args.out), 'checks': count, 'failures': failures,
                      'raw_prediction_audit': prediction_audit.get('performed')}))
    if failures:
        raise SystemExit(1)


def audit_predictions(args, protocol, sealed, outputs, check, close):
    import numpy as np

    def load(path):
        with np.load(path, allow_pickle=False) as a:
            return {k: a[k] for k in a.files}

    def canonical(a):
        h = hashlib.sha256()
        for k in sorted(a):
            v = np.ascontiguousarray(a[k])
            for x in (k.encode(), v.dtype.str.encode(), ','.join(map(str, v.shape)).encode()):
                h.update(x + b'\0')
            h.update(v.tobytes(order='C'))
        return h.hexdigest()

    data = load(args.split)
    check(canonical(data) == protocol['sealed_content_sha256'], 'raw/sealed_canonical_hash')
    check(set(data) >= {'x', 'y', 'idx', 'part'}, 'raw/sealed_fields')
    parts = {name: {k: v[data['part'] == value] for k, v in data.items()} for name, value in [('new', 1), ('old', 2)]}
    pred = {}
    file_records = []
    for record in sealed['model_readouts']:
        sha = record['child_sha256']
        path = args.predictions_root / sha / 'PREDICTIONS.npz'
        check(digest(path) == record['predictions_sha256'], 'raw/prediction_file/' + sha)
        pred[sha] = load(path)
        check(canonical(pred[sha]) == record['prediction_content_sha256'], 'raw/prediction_content/' + sha)
        file_records.append({'path': str(path.resolve()), 'sha256': digest(path)})
    base = pred[protocol['parent_params_sha256']]

    def compare_summary(y, b, c, expected, label):
        check(y.shape == b.shape == c.shape and y.ndim == 2, label + '/shape')
        if not len(y):
            check(expected == {'n': 0}, label + '/empty')
            return
        mask = y != -1
        check(np.all(mask.sum(axis=1) == protocol['labeled_positions_per_row']), label + '/labelled_positions')
        rb, rc = np.all((b == y) | ~mask, axis=1), np.all((c == y) | ~mask, axis=1)
        observed = {'n': len(y), 'em_base': float(rb.mean()), 'em_child': float(rc.mean()),
                    'delta': float(rc.mean() - rb.mean()), 'fixed': int((~rb & rc).sum()),
                    'broken': int((rb & ~rc).sum()), 'token_acc_base': float((b[mask] == y[mask]).mean()),
                    'token_acc_child': float((c[mask] == y[mask]).mean())}
        for k, v in observed.items():
            close(v, expected[k], label + '/' + k)

    construction_ids = {'twice_thrice': (13, 14), 'around': (12,), 'opposite': (11,),
                        'turn': (8,), 'and': (15,), 'after': (16,)}
    masks = {k: np.isin(parts['new']['x'], ids).any(axis=1) for k, ids in construction_ids.items()}
    masks['none'] = ~np.stack(list(masks.values())).any(axis=0)
    for name, method in sealed['methods'].items():
        selection = read(args.archive / 'fits' / name / 'SELECTION.json')
        fit_ids = np.asarray(selection['fit_record']['fit_ids'])
        for kind, result in method['selections'].items():
            child = pred[result['choice']['child_sha256']]
            for part in ('new', 'old'):
                y, b, c = parts[part]['y'], base[part], child[part]
                compare_summary(y, b, c, result['readout'][part], 'raw/' + name + '/' + kind + '/' + part)
                fit_mask = np.isin(parts[part]['idx'], fit_ids)
                expected_ids = selection['fit_record']['overlap_ids']['sealed_' + part]
                check(sorted(parts[part]['idx'][fit_mask].tolist()) == sorted(expected_ids), 'raw/' + name + '/fit_overlap_ids/' + part)
                for subset, rows in [('in_fit', fit_mask), ('not_in_fit', ~fit_mask)]:
                    compare_summary(y[rows], b[rows], c[rows], result['readout']['fit_coverage'][part][subset],
                                    'raw/' + name + '/' + kind + '/' + part + '/' + subset)
            for group, rows in masks.items():
                compare_summary(parts['new']['y'][rows], base['new'][rows], child['new'][rows],
                                result['readout']['new_by_construction'][group], 'raw/' + name + '/' + kind + '/construction/' + group)
    return {'performed': True, 'model_calls': 0, 'prediction_files': file_records,
            'sealed_split': {'path': str(args.split.resolve()), 'sha256': digest(args.split), 'canonical_sha256': canonical(data)},
            'all_primary_strict_construction_and_fit_id_metrics_recomputed_from_original_arrays': True}


def audit_edit_replay(root, protocol, sealed, check, close):
    manifest = read(root / 'SOURCE_READBACK.json')
    for entry in manifest['files']:
        # Readback manifests retain absolute provenance paths; use this explicit
        # archive root for reproducibility if the bundle has been moved.
        relative = entry['source'].split('/official/', 1)[1]
        path = root / relative
        check(path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256'], 'edit/original_source_file/' + relative)
    source = root / 'originals'
    plan = read(source / 'OFFICIAL_EXECUTION_PLAN.json')
    execution = read(source / 'OFFICIAL_EXECUTION_RECEIPT.json')
    program = read(source / 'OFFICIAL_PROGRAM_RUN_RECORD.json')
    result = read(source / 'runs/20261209T104907.371236Z/result.json')
    clock = read(root / 'CPU_ACCOUNTING.json')
    changes = read(root / 'ORIGINAL_257_NONZERO_DELTAS.json')
    check(execution['exit'] == 0 and execution['exception'] is None and execution['scientific_attempts'] == 1, 'edit/one_successful_replay')
    check(program['run']['status'] == 'ok' and program['run']['exit_code'] == 0, 'edit/program_success')
    check(plan['source_commit'] == protocol['source_commit'], 'edit/same_official_source')
    check(plan['forward_sha256'] == protocol['forward_sha256'], 'edit/same_forward')
    check(result['test_sha256'] == protocol['sealed_content_sha256'], 'edit/same_public_sealed')
    check(result['instance_id'] == protocol['parent_instance'], 'edit/same_instance')
    parent_choices = [s['choice'] for m in sealed['methods'].values() for s in m['selections'].values()
                      if s['choice']['child_sha256'] == protocol['parent_params_sha256']]
    check(bool(parent_choices) and all(c['file_sha256'] == program['inputs_sha256']['params.npz'] for c in parent_choices), 'edit/same_parent_file_bytes')
    check(plan['resources_before']['cpu.max'] == execution['resources_after']['cpu.max'] == protocol['cpu_max'], 'edit/same_cpu_quota')
    check(plan['resources_before']['memory.max'] == execution['resources_after']['memory.max'] == protocol['memory_max'], 'edit/same_memory_limit')
    check(result['replay']['exact'] and result['replay']['child_sha256'] == plan['expected_child_sha256'] == result['replay']['child_sha256_of_record'], 'edit/reported_exact_child')
    check(result['replay']['program_sha256'] == plan['program_sha256'] == program['program_sha256'], 'edit/program_identity')
    check(changes['source_sha256'] == result['replay']['deltas_sha256'] == program['deltas_sha256'], 'edit/delta_identity')
    check(result['replay']['n_changed'] == result['replay']['n_changed_of_record'] == changes['count'] == len(changes['rows']) == 257, 'edit/257_changes')
    coordinates = [(r['tensor'], tuple(r['index'])) for r in changes['rows']]
    check(len(set(coordinates)) == 257, 'edit/distinct_change_coordinates')
    check(all(math.isfinite(r['delta_float64']) and r['delta_float64'] != 0 and float.fromhex(r['delta_float64_hex']) == r['delta_float64'] for r in changes['rows']), 'edit/nonzero_finite_exact_delta_encoding')
    cb, ca = counters(plan['resources_before']['cpu.stat']), counters(execution['resources_after']['cpu.stat'])
    for k in ('usage', 'user', 'system'):
        key = 'cgroup_cpu_seconds_delta' if k == 'usage' else 'cgroup_' + k + '_seconds_delta'
        close(clock[key], (ca[k + '_usec'] - cb[k + '_usec']) / 1e6, 'edit/' + key)
    close(clock['cli_wall_seconds'], execution['real_cli_wall_ns'] / 1e9, 'edit/real_cli_clock')
    close(clock['outer_wall_seconds'], execution['real_outer_wall_ns'] / 1e9, 'edit/real_outer_clock')
    close(clock['driver_real_update_seconds'], program['run']['result']['update_s'], 'edit/update_clock')
    check(program['run']['result']['clock_reads'] == clock['driver_virtual_clock_reads'] == 0, 'edit/program_virtual_clock_unused')
    for part in ('new', 'old'):
        p = result[part]
        b, c = round(p['em_base'] * p['n']), round(p['em_child'] * p['n'])
        close(b / p['n'], p['em_base'], 'edit/' + part + '/base_count')
        close(c / p['n'], p['em_child'], 'edit/' + part + '/child_count')
        check(c - b == p['fixed'] - p['broken'], 'edit/' + part + '/paired_difference')
    close(result['gain_points'], 100 * (result['new']['em_child'] - result['new']['em_base']), 'edit/gain_points')
    close(result['clean_points'], 100 * (result['old']['em_child'] - result['old']['em_base']), 'edit/clean_points')
    return {'git_source_snapshot': manifest['git_commit'],
            'result_path': str((source / 'runs/20261209T104907.371236Z/result.json').resolve()),
            'result_sha256': digest(source / 'runs/20261209T104907.371236Z/result.json'),
            'source_readback_manifest_sha256': digest(root / 'SOURCE_READBACK.json'),
            'new': result['new'], 'old': result['old'], 'n_changed': 257,
            'canonical_child_sha256': result['replay']['child_sha256'], 'cost': clock,
            'replay_executed_in_this_review': False, 'raw_edit_prediction_arrays_available_in_archive': False,
            'fair_comparison_scope': 'Fixed known edit replay versus prospective BP recipes on the same parent and public SCAN split, same 4-CPU/8GiB host class. Original LLM program synthesis/search is unmeasured. Edit uses task-specific semantics and a different calibration coverage; the original edit lacks the same non-fit-ID diagnostic.'}


if __name__ == '__main__':
    main()
