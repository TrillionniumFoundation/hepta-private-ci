"""Independent adversarial checks for the HCSN weight editor.

The synthetic inputs here are deliberately small numerical counterexamples,
not an RSI capability dataset.  This file does not train a foundation model.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import torch

from config import HCSNConfig
from model import HCSNStem
from weight_edit_train import EditConfig, HeadTarget, WeightSpaceTrainer, _head_signal, evaluate_batches, objective


def main():
    torch.set_num_threads(1)
    torch.set_grad_enabled(True)
    root = Path(__file__).parent
    checks = {}
    config = HCSNConfig(width=8, layers=2, input_dim=4,
        heads={'value': {'dim': 1, 'kind': 'mse'}}, scan_mode='parallel')

    # All design features are zero: only the bias may change. The previous
    # implementation incorrectly marked all weight columns as updated.
    for dtype in (torch.float32, torch.bfloat16):
        model = HCSNStem(config, dtype=dtype)
        edit = EditConfig(column_block=8, update_body=False, update_input=False)
        trainer = WeightSpaceTrainer(model, edit)
        assert torch.is_grad_enabled(), 'constructor changed global grad state'
        for parameter in model.parameters():
            parameter.zero_()
        inputs, target = torch.zeros(2, 3, 4), torch.ones(2, 3, 1)
        record = trainer.step(inputs, {'value': HeadTarget(target)})
        assert torch.is_grad_enabled(), 'step changed caller grad state'
        assert record['accepted']
        detail = record['changes']['heads.value']
        state = trainer.state_dict()
        assert detail['actual_weight_changed_entries'] == 0
        assert detail['actual_bias_changed_entries'] == 1
        assert state['attempted_columns']['heads.value'] == list(range(8))
        assert state['updated_columns'] == {}
        assert state['updated_bias_indices']['heads.value'] == [0]
        assert state['unique_changed_parameter_elements'] is None
        evaluate_batches(model, [(inputs, {'value': HeadTarget(target)})])
        assert torch.is_grad_enabled(), 'evaluation changed caller grad state'
        checks[f'bias_only_coverage_{dtype}'] = {
            'accepted': True, 'attempted_columns': 8, 'actual_weight_columns': 0,
            'actual_weight_elements': 0, 'actual_bias_elements': 1,
            'caller_grad_state_preserved': True}

    # A single nonzero hidden coordinate must not mark adjacent zero keys.
    model = HCSNStem(config)
    trainer = WeightSpaceTrainer(model, EditConfig(column_block=8, update_body=False, update_input=False))
    for parameter in model.parameters():
        parameter.zero_()
    model.input_projection.weight[0, 0] = 1
    inputs = torch.ones(2, 3, 4)
    record = trainer.step(inputs, {'value': HeadTarget(torch.ones(2, 3, 1))})
    assert record['accepted']
    assert trainer.updated_columns['heads.value'] == {0}
    checks['sparse_key_actual_coverage'] = {'attempted_columns': 8, 'actual_weight_columns': [0]}

    # A rejected step must restore all tensors exactly while still rotating
    # the next attempted column block to avoid permanent starvation.
    torch.manual_seed(812)
    model = HCSNStem(config)
    trainer = WeightSpaceTrainer(model, EditConfig(column_block=2, update_body=False,
        update_input=False, min_improvement=1e6, max_backtracks=2))
    initial = {k: v.clone() for k, v in model.state_dict().items()}
    inputs, target = torch.randn(2, 3, 4), torch.randn(2, 3, 1)
    first = trainer.step(inputs, {'value': HeadTarget(target)})
    snapshot = trainer.state_dict()
    frozen_snapshot = json.dumps(snapshot, sort_keys=True)
    second = trainer.step(inputs, {'value': HeadTarget(target)})
    assert not first['accepted'] and not second['accepted']
    assert all(torch.equal(value, initial[name]) for name, value in model.state_dict().items())
    assert second['changes']['heads.value']['column_start'] == 2
    assert trainer.updated_columns == {} and trainer.updated_bias_indices == {}
    assert json.dumps(snapshot, sort_keys=True) == frozen_snapshot
    checks['rejection_and_rotation'] = {'bitwise_rollback': True,
        'next_column_start': 2, 'snapshot_not_aliased': True}

    # Missing components may carry NaN; an active NaN must fail before edits.
    prediction = torch.randn(2, 3, 4)
    values = torch.randn_like(prediction)
    mask = torch.tensor([[[1, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0]],
                         [[1, 1, 0, 0], [1, 0, 1, 0], [1, 1, 1, 1]]], dtype=torch.bool)
    values[~mask] = float('nan')
    loss, signal, _, _ = _head_signal(prediction, HeadTarget(values, mask=mask))
    assert torch.isfinite(loss) and torch.isfinite(signal).all()
    assert (signal[~mask] == 0).all()
    values[0, 0, 0] = float('nan')
    try:
        _head_signal(prediction, HeadTarget(values, mask=mask))
    except ValueError:
        pass
    else:
        raise AssertionError('nonfinite active MSE target accepted')
    try:
        _head_signal(prediction, HeadTarget(torch.full((2, 3), .5), kind='ce'))
    except ValueError:
        pass
    else:
        raise AssertionError('fractional CE label accepted')
    checks['target_masks'] = {'inactive_nan_safe': True, 'active_nan_rejected': True,
        'fractional_ce_rejected': True}

    # Weighted head objectives with different observed rows must have the
    # reported local derivative. Large clipping limit leaves it unmodified.
    torch.manual_seed(443)
    multi = HCSNStem(dataclasses.replace(config,
        heads={'a': {'dim': 3, 'kind': 'mse'}, 'b': {'dim': 2, 'kind': 'ce'}}))
    trainer = WeightSpaceTrainer(multi, EditConfig(max_hidden_relative_step=1e6))
    hidden = torch.randn(2, 3, 8)
    direction = torch.randn_like(hidden)
    a_mask = torch.tensor([[[1, 0, 0], [1, 1, 1], [0, 0, 0]],
                           [[0, 0, 0], [1, 1, 0], [0, 0, 0]]], dtype=torch.bool)
    a_values = torch.randn(2, 3, 3)
    a_values[~a_mask] = float('nan')
    targets = {'a': HeadTarget(a_values, mask=a_mask, scale=torch.tensor([.5, 1., 2.]), weight=.7),
               'b': HeadTarget(torch.tensor([[0, -100, 1], [1, -100, 0]]), kind='ce', weight=1.3)}
    delta, valid, _ = trainer._signals(hidden, targets, 1.)
    analytic = -float((delta * direction).sum()) / int(valid.sum())
    epsilon = 1e-3
    numerical = float((objective(hidden + epsilon * direction, trainer.heads, targets)[0] -
                       objective(hidden - epsilon * direction, trainer.heads, targets)[0]) / (2 * epsilon))
    assert abs(analytic - numerical) < 1e-3, (analytic, numerical)
    checks['weighted_multihead_derivative'] = {'analytic': analytic, 'finite_difference': numerical,
        'absolute_error': abs(analytic - numerical), 'union_observed_rows': int(valid.sum())}

    # Resume must preserve both the model and block/column schedule exactly.
    torch.manual_seed(991)
    model = HCSNStem(config)
    settings = EditConfig(column_block=3, blocks_per_step=1, audit_head_body=True)
    trainer = WeightSpaceTrainer(model, settings)
    inputs, target = torch.randn(2, 5, 4), torch.randn(2, 5, 1)
    for _ in range(2):
        trainer.step(inputs, {'value': HeadTarget(target)})
    replica = HCSNStem(config)
    replica.load_state_dict(model.state_dict())
    resumed = WeightSpaceTrainer(replica, dataclasses.replace(settings))
    resumed.load_state_dict(trainer.state_dict())
    reference = trainer.step(inputs, {'value': HeadTarget(target)})
    actual = resumed.step(inputs, {'value': HeadTarget(target)})
    assert reference['accepted'] == actual['accepted']
    assert reference['objective_after'] == actual['objective_after']
    assert trainer.state_dict() == resumed.state_dict()
    assert all(torch.equal(a, b) for a, b in zip(model.parameters(), replica.parameters()))
    assert all(p.grad is None for p in model.parameters())
    checks['resume'] = {'next_update_bitwise_equal': True, 'coverage_equal': True, 'parameter_gradients_absent': True}

    output = {'scope': 'small numerical counterexamples, not foundation or RSI capability evidence',
        'trainer_sha256': hashlib.sha256((root / 'weight_edit_train.py').read_bytes()).hexdigest(),
        'torch_version': torch.__version__, 'checks': checks, 'all_passed': True}
    path = root / 'weight_edit_independent_review.json'
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
