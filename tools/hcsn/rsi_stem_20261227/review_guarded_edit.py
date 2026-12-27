"""Counterexample tests for training-replay retention and rollback."""
from __future__ import annotations

import dataclasses
import hashlib
import io
import json
from pathlib import Path

import torch

from config import HCSNConfig
from model import HCSNStem
from weight_edit_train import EditConfig, HeadTarget, WeightSpaceTrainer
from guarded_edit import HeadContract, ReplayAcceptanceGuard, ReplayBatch, RetentionRule


def main():
    torch.set_num_threads(1)
    torch.set_grad_enabled(True)
    root = Path(__file__).parent
    checks = {}
    config = HCSNConfig(width=8, layers=1, input_dim=4,
        heads={'value': {'dim': 1, 'kind': 'mse'}}, scan_mode='parallel')
    contract = HeadContract('Value', 'mse', 'numerical_test_unit', 'test_objective',
        'test_scalar_target_v1', 'identity_training_scale')
    inputs = torch.zeros(2, 3, 4)

    def zero_model():
        model = HCSNStem(config)
        trainer = WeightSpaceTrainer(model, EditConfig(update_body=False, update_input=False,
            column_block=8, max_backtracks=3))
        for parameter in model.parameters():
            parameter.zero_()
        return model, trainer

    model, trainer = zero_model()
    replay = ReplayBatch(inputs, {'value': HeadTarget(torch.zeros(2, 3, 1), provenance='synthetic_counterexample')},
        {'value': contract}, source_id='numerical_old_task_zero')
    guard = ReplayAcceptanceGuard(model, [replay], {'value': RetentionRule()}, reference_id='counterexample_initial')
    initial = {name: value.clone() for name, value in model.state_dict().items()}
    record = trainer.step(inputs, {'value': HeadTarget(torch.ones(2, 3, 1))}, acceptance_guard=guard)
    assert not record['accepted']
    assert all(value < record['objective_before'] for value in record['candidate_objectives'])
    assert all(item is not None and not item['accepted'] for item in record['candidate_guards'])
    assert all(torch.equal(initial[name], value) for name, value in model.state_dict().items())
    assert trainer.updated_columns == {} and trainer.updated_bias_indices == {}
    no_guard_model, no_guard_trainer = zero_model()
    no_guard = no_guard_trainer.step(inputs, {'value': HeadTarget(torch.ones(2, 3, 1))})
    assert no_guard['accepted']
    checks['new_task_improves_old_task_degrades'] = {'without_guard_accepted': True,
        'guarded_accepted': False, 'all_candidates_improved_new_objective': True,
        'guard_rejections': len(record['candidate_guards']), 'rollback_bitwise': True}

    # A guard rejection should shrink the same proposal, not end training.
    model, trainer = zero_model()
    model.heads['value'].weight.fill_(1.)
    guard = ReplayAcceptanceGuard(model, [replay], {'value': RetentionRule(max_loss_increase=.003,
        max_prediction_drift=.0026)}, reference_id='fixed_teacher_counterexample')
    reference_before = guard.manifest()
    record = trainer.step(inputs, {'value': HeadTarget(torch.ones(2, 3, 1))}, acceptance_guard=guard)
    assert record['accepted'] and record['alpha'] == .25
    assert [v['accepted'] for v in record['candidate_guards']] == [False, False, True]
    assert guard.manifest() == reference_before, 'guard reference drifted after candidate calls'
    checks['backtracking_with_fixed_teacher'] = {'accepted_alpha': record['alpha'],
        'guard_acceptance_sequence': [v['accepted'] for v in record['candidate_guards']],
        'final_guard_heads': record['candidate_guards'][-1]['details']['heads'],
        'reference_fixed': True}

    # Different roles may have different masks, dimensions, and units.
    multi_config = dataclasses.replace(config, heads={'value': {'dim': 3, 'kind': 'mse'},
        'action': {'dim': 2, 'kind': 'ce'}})
    multi = HCSNStem(multi_config)
    WeightSpaceTrainer(multi)
    x = torch.randn(2, 3, 4)
    y = torch.randn(2, 3, 3)
    mask = torch.tensor([[[1, 0, 0], [1, 1, 1], [0, 0, 0]],
                         [[1, 1, 0], [0, 0, 0], [1, 0, 0]]], dtype=torch.bool)
    y[~mask] = float('nan')
    contracts = {'value': dataclasses.replace(contract, units='task_value_vector', target_schema_id='vector3'),
        'action': HeadContract('Decision', 'ce', 'categorical_action_id', 'test_objective',
            'actions_AB_v1', 'no_numeric_normalization')}
    batch = ReplayBatch(x, {'value': HeadTarget(y, mask=mask, scale=torch.tensor([1., 2., 4.])),
        'action': HeadTarget(torch.tensor([[0, -100, 1], [1, -100, 0]]), kind='ce')},
        contracts, 'synthetic_mask_contract_counterexample')
    rules = {'value': RetentionRule(max_prediction_drift=.1), 'action': RetentionRule(max_prediction_drift=.1)}
    guard = ReplayAcceptanceGuard(multi, [batch], rules, reference_id='multihead_test_reference')
    accepted, details = guard(multi)
    assert accepted
    assert details['heads']['value']['active_components'] == int(mask.sum()) == 7
    assert details['heads']['action']['active_components'] == 4
    assert details['heads']['value']['units'] == 'task_value_vector'
    assert details['heads']['action']['units'] == 'categorical_action_id'
    frozen = guard.manifest()
    leaked = guard.manifest()
    leaked['reference_metrics']['value']['loss'] = -100
    assert guard.manifest() == frozen
    # Original caller tensors are copied; later external mutation cannot
    # silently alter a gate's reference corpus.
    y.fill_(999)
    accepted_after_mutation, after_mutation = guard(multi)
    assert accepted_after_mutation and details == after_mutation
    checks['mask_units_and_anchor_freeze'] = {'value_components': 7, 'action_labels': 4,
        'per_head_units_preserved': True, 'caller_tensor_mutation_isolated': True,
        'manifest_snapshot_isolated': True}

    # The fixed reference and teacher must survive a process checkpoint.
    # Restoration takes no current model, so it cannot silently adopt one.
    memory_file = io.BytesIO()
    torch.save(guard.state_dict(), memory_file)
    memory_file.seek(0)
    saved_guard = torch.load(memory_file, weights_only=True)
    restored_guard = ReplayAcceptanceGuard.from_state_dict(saved_guard)
    assert restored_guard.manifest() == guard.manifest()
    assert restored_guard(multi) == guard(multi)
    multi.heads['value'].bias.add_(.25)
    assert restored_guard(multi) == guard(multi)
    assert restored_guard.manifest() == frozen
    corrupted = guard.state_dict()
    corrupted['batches'][0]['inputs'][0, 0, 0] += 1
    try:
        ReplayAcceptanceGuard.from_state_dict(corrupted)
    except ValueError as error:
        assert 'hash mismatch' in str(error)
    else:
        raise AssertionError('substituted replay input accepted during restore')
    checks['guard_checkpoint'] = {'torch_weights_only_roundtrip': True,
        'original_teacher_and_baseline_preserved': True, 'changed_candidate_same_decision': True,
        'altered_anchor_hash_rejected': True}

    bad_batch = dataclasses.replace(batch, contracts={**contracts,
        'value': dataclasses.replace(contracts['value'], units='different_unit')})
    try:
        ReplayAcceptanceGuard(multi, [batch, bad_batch], rules, reference_id='invalid_mix')
    except ValueError as error:
        assert 'mismatch' in str(error)
    else:
        raise AssertionError('mixed units accepted')
    for partition in ('development', 'validation', 'test'):
        try:
            ReplayAcceptanceGuard(multi, [dataclasses.replace(batch, partition=partition)], rules,
                reference_id='invalid_partition')
        except ValueError as error:
            assert 'forbidden' in str(error)
        else:
            raise AssertionError('held-out data accepted by optimizer gate')
    checks['contract_and_partition_rejection'] = {'mixed_units_rejected': True,
        'development_validation_test_rejected': True}

    # An exception after candidate application must restore every parameter
    # and must not advance optimizer state or leak the no-grad context.
    model, trainer = zero_model()
    initial = {name: value.clone() for name, value in model.state_dict().items()}
    trainer_initial = trainer.state_dict()
    def failed_guard(candidate):
        assert any(not torch.equal(initial[name], value) for name, value in candidate.state_dict().items())
        raise RuntimeError('intentional_guard_failure')
    try:
        trainer.step(inputs, {'value': HeadTarget(torch.ones(2, 3, 1))}, acceptance_guard=failed_guard)
    except RuntimeError as error:
        assert str(error) == 'intentional_guard_failure'
    else:
        raise AssertionError('guard exception was suppressed')
    assert all(torch.equal(initial[name], value) for name, value in model.state_dict().items())
    assert trainer.state_dict() == trainer_initial
    assert torch.is_grad_enabled()
    checks['guard_exception'] = {'model_bitwise_restored': True, 'trainer_state_unchanged': True,
        'caller_grad_mode_restored': True, 'exception_propagated': True}

    output = {'scope': 'synthetic numeric counterexamples; training-replay gate, not an RSI test result',
        'trainer_sha256': hashlib.sha256((root / 'weight_edit_train.py').read_bytes()).hexdigest(),
        'guard_sha256': hashlib.sha256((root / 'guarded_edit.py').read_bytes()).hexdigest(),
        'checks': checks, 'all_passed': True}
    path = root / 'guarded_edit_qualification.json'
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
