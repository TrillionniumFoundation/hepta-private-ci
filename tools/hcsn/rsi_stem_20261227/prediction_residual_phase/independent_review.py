"""Independent CPU functional review; no source edits, training, or test data."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch

PHASE = Path('/tmp/hcsn_stem49878/prediction_residual_phase')
ROOT = Path('/tmp/hcsn_stem49878/prediction_residual_qualification_v2/integration')
sys.path.insert(0, str(PHASE))
from common import Moments, decode_features, sha_file, source_hashes
from collect import temporal_folds, parent_transition_exposure
from fit import training_statistics, feature_index, data_arrays
from runtime import ResidualRuntime, decode


def main():
    torch.set_num_threads(1)
    plan = json.loads((ROOT / 'plan.json').read_text())
    assert source_hashes() == plan['phase_sources']
    artifact = ROOT / 'fit/all/residual_model.pt'
    runtime = ResidualRuntime(artifact, sha_file(artifact), plan['frozen_source'])
    train = data_arrays(plan, 'train')
    raw = train['raw'][:3].copy()
    output = runtime(raw)
    h = output['hidden'].float()
    head = runtime.model.heads['prediction']
    delta = torch.nn.functional.linear(h, head.weight, head.bias)
    std = torch.as_tensor(plan['normalization']['feature_std'][:4], dtype=torch.float64)
    mean = torch.as_tensor(plan['normalization']['feature_mean'][:4], dtype=torch.float64)
    current = torch.as_tensor(raw[:, :, :4], dtype=torch.float64)
    manual_raw = current + std * delta.double()
    assert torch.equal(manual_raw, output['prediction_raw'])
    assert torch.equal((current - mean) / std + delta.double(), output['prediction_normalized'])
    extreme = torch.tensor([[[1e8, -1e8, 0., 1e5]]], dtype=torch.float64)
    zero = torch.zeros_like(extreme, dtype=torch.float32)
    assert torch.equal(decode(extreme, zero, plan['normalization'])[0], extreme)
    nonzero = torch.tensor([[[.25, -.5, 2., -3.]]], dtype=torch.float32)
    assert torch.equal(decode(extreme, nonzero, plan['normalization'])[0], extreme + std * nonzero.double())
    future_change = raw.copy()
    future_change[:, 11:, :4] += 1e4
    changed = runtime(future_change)
    assert torch.equal(output['prediction_raw'][:, :11], changed['prediction_raw'][:, :11])

    index = feature_index(ROOT, plan, 'all')
    total, fits, validations, description = training_statistics(plan, index, train)
    all_x = []
    for record in index['chunks']:
        if record['partition'] == 'train':
            with np.load(record['path'], allow_pickle=False) as data:
                all_x.append(decode_features(data))
    x = np.concatenate(all_x)
    y = (train['next_raw'].astype(np.float64) - train['raw'][:, :-1, :4]) / std.numpy()
    max_stats_error = 0.
    max_score_error = 0.
    for fold, (fitting, validation) in enumerate(zip(fits, validations)):
        for group, mask in [
            (fitting, np.broadcast_to(train['fold_fit'][fold, :, None], y.shape[:2])),
            (validation, train['fold_validation'][fold, :, None] & ~train['parent_exposed']),
        ]:
            direct = Moments(x.shape[-1])
            direct.update(x[mask], y[mask])
            assert group.n == int(mask.sum())
            for name in ('mx', 'my', 'xx', 'xy', 'yy'):
                max_stats_error = max(max_stats_error, float(np.abs(getattr(group, name) - getattr(direct, name)).max()))
            assert max_stats_error < 1e-8
            for weights, bias in group.heads().values():
                score = np.square(x[mask].astype(np.float64) @ weights.astype(np.float64) + bias.astype(np.float64) - y[mask]).sum(0)
                max_score_error = max(max_score_error, float(np.abs(group.score((weights, bias)) - score).max()))
            assert max_score_error < 1e-8
    starts, ends = train['times'][:, 0], train['times'][:, -1]
    fm, vm, folds = temporal_folds(starts, ends)
    assert all(ends[fm[i]].max() < starts[vm[i]].min() for i in range(len(folds)))
    sample_times = np.asarray([[1, 2, 3, 4], [0, 1, 2, 3], [8, 9, 10, 11]])
    exposed, _ = parent_transition_exposure(sample_times, np.asarray([17, 19, 23]), {17})
    assert exposed.tolist() == [[True, True, True], [False, True, True], [False, False, False]]
    source = Path(plan['frozen_source'])
    sys.path.insert(0, str(source))
    from checkpoint_runtime import CheckpointRuntime
    try:
        CheckpointRuntime(artifact, expected_sha256=sha_file(artifact), allow_qualification_checkpoint=True)
    except (ValueError, KeyError) as exc:
        old_rejected = True
        old_rejection_type = type(exc).__name__
    else:
        raise AssertionError('old v1 runtime accepted increment schema')
    result = dict(
        schema='hepta.hcsn.prediction-residual-independent-review.v1', passed=True,
        phase_source_hashes=source_hashes(), artifact_sha256=sha_file(artifact),
        actual_training_windows_used=len(raw), external_test_used=False, training_updates=0,
        qualification_model_only=True, target_scale_quality_claim=False,
        checks=dict(raw_decoder_equals_direct_formula=True, normalized_decoder_equals_direct_formula=True,
            zero_delta_unclipped_exact_persistence=True, nonzero_delta_unclipped_affine_rule=True,
            future_perturbation_prefix_unchanged=True, old_v1_runtime_rejects_new_schema=old_rejected,
            old_v1_rejection_exception_type=old_rejection_type,
            per_fold_group_statistics_match_direct_rows=True, fold_purge_strict=True,
            overlap_parent_pair_exclusion=True),
        max_group_statistics_abs_error=max_stats_error, max_moment_score_vs_direct_sse_abs_error=max_score_error,
        limitations=['Tiny CPU actual-data pipeline, no target-scale performance claim',
            'Parent body and normalization are fixed across folds; validation is conditional retrospective selection',
            'Different device/batch/chunk FP32 kernels need numerical measurement; no bitwise equivalence claimed'])
    path = Path('/tmp/hcsn_stem49878/rsi_data_audit/PREDICTION_RESIDUAL_INDEPENDENT_REVIEW.json')
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
