"""Synthetic numerical, censor, grouping, cache and checkpoint-lineage gates."""
import argparse
import json
from pathlib import Path
import tempfile
import zipfile
import numpy as np
import retrospective_core as c
import evaluate as e
from materialize_predefined_baselines import fixed_patches


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase-source', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--require-torch', action='store_true')
    args = p.parse_args()
    common, fit = c.import_phase(args.phase_source)
    results = {}
    def ok(name, condition):
        if not bool(condition):
            raise AssertionError(name)
        results[name] = True
    def reject(name, fn):
        try:
            fn()
        except (ValueError, AssertionError, FileExistsError):
            results[name] = True
            return
        raise AssertionError(name + ' was not rejected')
    duration = np.asarray([0., 1000., 3000.])
    labels = np.asarray([0, 1, 1], np.int8)
    group = np.asarray([b'a', b'a', b'b'])
    log = np.asarray([0., np.log(2), np.log(2)])
    probabilities = np.asarray([.1, .8, .4])
    pred = dict(log_location=log, back_transformed_log_location_ms=np.expm1(log) * 1000., nonzero_exit_probability=probabilities)
    actual = c.score(duration, labels, group, pred)
    sq = (log - np.log1p(duration / 1000.))**2
    br = (probabilities - labels)**2
    expected = dict(log_MSE=sum(sq) / 3, log_MAE=sum(abs(log - np.log1p(duration / 1000.))) / 3,
                    Brier=sum(br) / 3, binary_log_loss_nats=(-np.log(.9) - np.log(.8) - np.log(.4)) / 3,
                    request_group_mean_log_MSE=((sq[0] + sq[1]) / 2 + sq[2]) / 2,
                    request_group_mean_Brier=((br[0] + br[1]) / 2 + br[2]) / 2,
                    raw_backtransformed_log_location_MAE_ms=float(np.mean(abs(np.expm1(log) * 1000 - duration))))
    for name, value in expected.items():
        ok('hand_' + name, abs(actual['metrics'][name] - value) < 1e-14)
    ok('unequal_group_weight_differs_from_row_weight', actual['metrics']['request_group_mean_log_MSE'] != actual['metrics']['log_MSE'])
    empty = c.score(duration[:0], labels[:0], group[:0], {k: v[:0] for k, v in pred.items()})
    ok('empty_is_unavailable_not_zero', empty['status'] == 'unavailable_empty_cohort' and all(v is None for v in empty['metrics'].values()))
    for name, key, value in [('nonfinite', 'log_location', np.nan), ('negative_log', 'log_location', -.1), ('decoder_scope', 'log_location', c.MAX_LOG + 1), ('probability', 'nonzero_exit_probability', 1.1), ('wrong_backtransform', 'back_transformed_log_location_ms', 50.)]:
        bad = {k: v.copy() for k, v in pred.items()}; bad[key][0] = value
        reject('reject_' + name, lambda bad=bad: c.score(duration, labels, group, bad))
    reject('unknown_exit_not_imputed', lambda: c.score(duration, np.asarray([0, -1, 1]), group, pred))
    reject('unknown_duration_not_imputed', lambda: c.score(np.asarray([0., np.nan, 3000.]), labels, group, pred))
    mask_data = dict(duration_ms=duration, exit_nonzero=labels, request_group_id=group, cohort_mask=np.asarray([[True, True, True], [False, True, True]]))
    bad = {k: v.copy() for k, v in pred.items()}; bad['nonzero_exit_probability'][0] = np.nan
    reject('bad_row_cannot_hide_in_secondary_cohort', lambda: c.all_scores(mask_data, bad, ['primary', 'secondary']))
    split = np.asarray([0, 0, 0, 1, 1, 2, 2, 2, 2, 3], np.int8)
    measurement = np.asarray([1, 1, 0, 1, 0, 1, 1, 0, 1, 1], bool)
    active = measurement & (split < 3)
    indices = {name: np.flatnonzero((split == i) & active).astype(np.int64) for i, name in enumerate(c.SPLIT_NAMES)}
    counts = dict(rows=10, train=2, development=1, retrospective_test=3)
    c.check_indices(split, active, active, measurement, indices, counts)
    ok('fixed_cohort_and_censored_mask_valid', True)
    bad = dict(indices); bad['retrospective_test'] = bad['retrospective_test'][:-1]
    reject('cannot_remove_hard_test_row', lambda: c.check_indices(split, active, active, measurement, bad, counts))
    different = active.copy(); different[7] = True
    reject('cannot_promote_censored_row', lambda: c.check_indices(split, different, different, measurement, indices, counts))
    reject('duration_exit_masks_must_agree', lambda: c.check_indices(split, active, different, measurement, indices, counts))
    source = np.asarray([format(i + 1, '064x') for i in range(10)], dtype='S64')
    groups = np.asarray([format(i + 101, '064x') for i in range(10)], dtype='S64')
    c.check_ids(source, groups, split); ok('valid_opaque_groups', True)
    repeated = source.copy(); repeated[2] = repeated[1]
    reject('duplicate_source_job_rejected', lambda: c.check_ids(repeated, groups, split))
    crossing = groups.copy(); crossing[5] = crossing[0]
    reject('request_group_cross_split_rejected', lambda: c.check_ids(source, crossing, split))
    malformed = groups.copy(); malformed[0] = b'not-a-hash'
    reject('malformed_group_identifier', lambda: c.check_ids(source, malformed, split))
    start = np.asarray([1000, 2000, 3000], np.int64); end = start + duration.astype(np.int64)
    target = dict(duration_ms=duration, exit_nonzero=labels, start_unix_ms=start, end_unix_ms=end,
                  disposition=np.asarray([b'observed_zero_exit', b'observed_nonzero_exit', b'observed_nonzero_exit'], dtype='S40'))
    c.check_test_labels(target, 0, 10000); ok('valid_supervisor_elapsed_contract', True)
    for name, key, position, value in [('cross_time_boundary', 'end_unix_ms', 2, 10000), ('wrong_wall_duration', 'duration_ms', 0, 1), ('timeout_not_zero_exit', 'disposition', 0, b'timeout_censored')]:
        bad = {k: v.copy() for k, v in target.items()}; bad[key][position] = value
        reject(name, lambda bad=bad: c.check_test_labels(bad, 0, 10000))
    def raw(timeout):
        row = np.zeros(16, np.float64); row[0] = 1.; row[8] = timeout; row[12] = 1.
        return row
    train_raw = np.asarray([raw(1)]); dev_raw = np.asarray([raw(2)]); test_raw = np.asarray([raw(1), raw(2), raw(3)])
    norm = dict(resource_mean=[0.] * 4, resource_std=[1e-8, 1., 1., 1.])
    mask = np.ones(test_raw.shape, bool); mask[:, 8:12] = test_raw[:, 12:16] == 1
    unused, q, clipping = c.check_raw(test_raw, mask, common.normalize, norm)
    train_q = common.normalize(train_raw, norm)[1]; dev_q = common.normalize(dev_raw, norm)[1]
    cohorts = c.novelty_cohorts(test_raw, q, train_raw, dev_raw, train_q, dev_q)
    ok('raw_and_q24_novelty_kept_distinct', int(cohorts['raw_new_train'].sum()) == 2 and int(cohorts['q24_new_train'].sum()) == 0)
    ok('train_development_reference_uses_inputs_only', int(cohorts['raw_new_train_development'].sum()) == 1)
    ok('all_predetermined_cohorts_including_empty', list(cohorts) == c.protocol_definition()['cohorts'] and not cohorts['exe_hepta_binary'].any())
    badmask = mask.copy(); badmask[0, 9] = True
    reject('presence_mask_contract', lambda: c.check_raw(test_raw, badmask, common.normalize, norm))
    badraw = test_raw.copy(); badraw[0, 9] = 5.
    reject('missing_resource_not_observed_zero_or_imputed', lambda: c.check_raw(badraw, mask, common.normalize, norm))
    ok('Q24_duplicate_multiplicity_preserved', c.duplicate_summary(q)['presentations_above_one_per_input'] == 2)
    ok('numeric_signed_zero_row_equality', c.row_keys(np.asarray([[0., 1.]])) == c.row_keys(np.asarray([[-0., 1.]])))
    unique, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    ok('cache_expansion_retains_all_rows', np.array_equal(np.asarray([7.])[inv], [7., 7., 7.]))
    with tempfile.TemporaryDirectory(prefix='worker-test-synthetic-') as tmp:
        tmp = Path(tmp)
        nested = tmp / 'new-output' / 'synthetic-arm' / 'chunks' / '00000000.npz'
        c.write_npz(nested, value=np.asarray([1., 2.]))
        with np.load(nested, allow_pickle=False) as a:
            ok('nested_npz_parent_created_and_bytes_readable', np.array_equal(a['value'], [1., 2.]))
        original_hash = c.sha_file(nested)
        reject('nested_npz_rejects_overwrite', lambda: c.write_npz(nested, value=np.asarray([3.])))
        ok('refused_npz_overwrite_preserves_original', c.sha_file(nested) == original_hash)
        sample = np.arange(30, dtype=np.float64).reshape(10, 3)
        np.savez_compressed(tmp / 'fixture.npz', safe=sample, fortran=np.asfortranarray(sample), private_object=np.asarray([{'not_read': True}], dtype=object))
        with zipfile.ZipFile(tmp / 'fixture.npz') as a:
            selected = c.selected_rows(a, 'safe', np.asarray([7, 1, 3], np.int64), 10, np.float64)
            ok('selected_rows_preserve_explicit_order', np.array_equal(selected, sample[[7, 1, 3]]))
            reject('reject_fortran_layout', lambda: c.selected_rows(a, 'fortran', np.asarray([1], np.int64), 10, np.float64))
            reject('reject_object_member', lambda: c.selected_rows(a, 'private_object', np.asarray([0], np.int64), 1))
            reject('reject_duplicate_whitelist', lambda: c.selected_rows(a, 'safe', np.asarray([1, 1], np.int64), 10))
        contract = dict(arm='synthetic', profile='cold', normalization='n', weights='w')
        h = e.immutable_contract(tmp / 'contract.json', contract)
        ok('same_contract_idempotent', e.immutable_contract(tmp / 'contract.json', contract) == h)
        for key in ('arm', 'profile', 'normalization', 'weights'):
            changed = dict(contract); changed[key] += '-changed'
            reject('cache_rejects_changed_' + key, lambda changed=changed: e.immutable_contract(tmp / 'contract.json', changed))
        train = dict(features=np.repeat(np.eye(16, dtype=np.float64)[:2], [3, 2], axis=0), log_duration=np.asarray([0., 1., 2., 3., 4.]), exit_nonzero=np.asarray([0, 0, 1, 0, 1]))
        patches, unused_x, unused_inv, stats = fixed_patches(train, fit.compressed, fit.pack)
        ok('constant_formula_hand_mean', np.array_equal(patches['constant']['cost_bias'], np.asarray([2.], np.float32)))
        logit = np.log(.4 / .6)
        ok('constant_FP32_symmetric_logits', np.array_equal(patches['constant']['exit_bias'], np.asarray([-.5 * logit, .5 * logit], np.float32)))
        ok('exe_shrink20_formula', patches['exe_shrink20']['cost_weight'][0, 0] == np.float32((3. + 20 * 2.) / 23.))
        ok('absent_exe_falls_back_to_global_prior', patches['exe_shrink20']['cost_weight'][0, 7] == np.float32(2.))
        qualify_torch(tmp, args.require_torch, fit, norm, ok, reject, results)
    result = dict(schema=c.SCHEMA + '.synthetic-qualification', passed=all(value is True for value in results.values()), created_utc=c.timestamp(),
                  checks=results, check_count=len(results), source_hashes=c.source_hashes(), baseline_materializer_sha256=c.sha_file(Path(__file__).with_name('materialize_predefined_baselines.py')),
                  actual_TEST_or_future_arrays_loaded=False, real_models_loaded=False, GPU_used=False, synthetic_only=True)
    c.write_json(args.output, result)
    print(json.dumps(dict(passed=result['passed'], checks=len(results), path=str(Path(args.output).resolve()), sha256=c.sha_file(args.output), synthetic_only=True)))


def qualify_torch(tmp, require_torch, fit, norm, ok, reject, results):
    try:
        import torch
    except ImportError:
        if require_torch:
            raise
        results['cpu_mmap_lineage_checks'] = 'not_run_no_torch'
        return
    patch = fit.pack(np.arange(16) / 100, .2, np.arange(16) / 200, -.3)
    state = {name: torch.from_numpy(patch[key]) for name, key in {'heads.cost_log.weight': 'cost_weight', 'heads.cost_log.bias': 'cost_bias', 'heads.exit_class.weight': 'exit_weight', 'heads.exit_class.bias': 'exit_bias'}.items()}
    profile = {'synthetic': True}; config = {'width': 16, 'synthetic': True}
    receipt = dict(profile=profile, parent_sources={}, config=config, actual_parameters=sum(v.numel() for v in state.values()), parent_sha256='a' * 64, initial_body=False)
    selection = {'sha256': 'b' * 64}; patch_binding = {'sha256': 'c' * 64}
    artifact = dict(schema='hepta.hcsn.stem.worker-cost-role.v1', phase_sources=c.PHASE_HASHES, normalization=norm, collector_profile=profile, parent_sources={}, config=config, model=state,
                    lineage=dict(plan_sha256=c.PLAN_SHA, worker_dataset_sha256=c.DATA_SHA, selection_sha256=selection['sha256'], patch_sha256=patch_binding['sha256'], parent_checkpoint_sha256='a' * 64,
                                 initial_body=False, worker_test_used=False, development_used_for_selection=False))
    path = tmp / 'synthetic.pt'; torch.save(artifact, path)
    e.check_artifact_metadata(c.file_binding(path), selection, patch_binding, patch, receipt, norm)
    ok('cpu_mmap_lineage_and_head_bytes_match', True)
    wrong = dict(selection, sha256='d' * 64)
    reject('CPU_mmap_rejects_wrong_selection', lambda: e.check_artifact_metadata(c.file_binding(path), wrong, patch_binding, patch, receipt, norm))
    wrongpatch = {k: v.copy() for k, v in patch.items()}; wrongpatch['cost_bias'][0] += 1.
    reject('CPU_mmap_rejects_different_head', lambda: e.check_artifact_metadata(c.file_binding(path), selection, patch_binding, wrongpatch, receipt, norm))


if __name__ == '__main__':
    main()
