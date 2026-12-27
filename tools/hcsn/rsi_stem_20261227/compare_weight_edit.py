"""Real development-text ablations and local-target numerical qualifications.

This does not supply genuine RSI labels or an unseen foundation-model test.
The history-exposed text is used only to detect implementation failures.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import time
from pathlib import Path

import torch

from config import HCSNConfig
from model import HCSNLanguageModel, HCSNStem
from weight_edit_train import EditConfig, HeadTarget, WeightSpaceTrainer, evaluate_batches, _head_signal


def local_signal_checks():
    torch.manual_seed(121)
    prediction = torch.randn(2, 3, 4)
    direction = torch.randn_like(prediction)
    mask = torch.tensor([[[1, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0]],
                         [[1, 1, 0, 0], [1, 0, 1, 0], [1, 1, 1, 1]]], dtype=torch.bool)
    values = torch.randn_like(prediction)
    values[~mask] = float('nan')
    targets = {
        'unequal_component_mask_mse': HeadTarget(values, mask=mask, scale=torch.tensor([.5, 1., 2., 4.])),
        'masked_ce': HeadTarget(torch.tensor([[0, 1, -100], [3, 2, 0]]), kind='ce'),
    }
    checks = {}
    epsilon = 1e-3
    for name, target in targets.items():
        loss, signal, valid, count = _head_signal(prediction, target)
        plus = _head_signal(prediction + epsilon * direction, target)[0]
        minus = _head_signal(prediction - epsilon * direction, target)[0]
        numerical = float((plus - minus) / (2 * epsilon))
        analytic = float(-(signal * direction).sum() / int(valid.sum()))
        error = abs(numerical - analytic)
        checks[name] = {'loss': float(loss), 'active_components': count,
                        'numerical_directional_derivative': numerical,
                        'analytic_directional_derivative': analytic, 'absolute_error': error}
        if error > 2e-3:
            raise AssertionError((name, error))
    try:
        _head_signal(prediction, HeadTarget(torch.ones(2, 3) * .5, kind='ce'))
    except ValueError:
        checks['fractional_ce_rejected'] = True
    else:
        raise AssertionError('fractional CE labels silently truncated')
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', default='/workspace/scratch/131612d1dcfb/char/data/tinyshakespeare/input.txt')
    parser.add_argument('--output', default='/tmp/hcsn_stem49878/scale_design/weight_edit_ablation.json')
    parser.add_argument('--steps', type=int, default=64)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.set_grad_enabled(False)
    raw = Path(args.source).read_bytes()
    train = torch.tensor(list(raw[:65536]), dtype=torch.long)
    validation = torch.tensor(list(raw[80000:96384]), dtype=torch.long)
    batch, length = 4, 32
    def batches(data, count=8):
        for k in range(count):
            start = k * batch * length
            chunk = data[start:start + batch * length + 1]
            yield chunk[:-1].reshape(batch, length), chunk[1:].reshape(batch, length)
    config = HCSNConfig(width=32, layers=2, vocab_size=256, scan_mode='parallel')
    torch.manual_seed(49878)
    model = HCSNLanguageModel(config)
    initial = {k: v.clone() for k, v in model.state_dict().items()}
    edit = EditConfig(column_block=32, blocks_per_step=2, fit_tokens=128,
                      head_target_step=.5, body_target_step=.08, input_target_step=.01,
                      max_relative_weight_update=.15, max_backtracks=4, scan_mode='parallel')
    output = {'exposure': 'historically used development source; no unseen/foundation claim',
              'source': args.source, 'steps_per_condition': args.steps,
              'model': dataclasses.asdict(config), 'target_numerical_checks': local_signal_checks(),
              'conditions': {}}
    modes = {
        'all_parameters': edit,
        'head_only_frozen_random_body': dataclasses.replace(edit, update_body=False, update_input=False),
        'body_only_frozen_head_and_input': dataclasses.replace(edit, update_heads=False, update_input=False),
    }
    for name, settings in modes.items():
        model = HCSNLanguageModel(config)
        model.load_state_dict(initial)
        trainer = WeightSpaceTrainer(model, settings)
        before = evaluate_batches(model, batches(validation), scan_mode='parallel')
        records = []
        started = time.perf_counter()
        for index in range(args.steps):
            settings.audit_head_body = name == 'all_parameters' and index in (0, args.steps-1)
            start = (index * batch * length) % (len(train) - batch * length - 1)
            chunk = train[start:start + batch * length + 1]
            records.append(trainer.step(chunk[:-1].reshape(batch, length), chunk[1:].reshape(batch, length)))
        elapsed = time.perf_counter() - started
        after = evaluate_batches(model, batches(validation), scan_mode='parallel')
        output['conditions'][name] = {'validation_before': before, 'validation_after': after,
                                     'elapsed_seconds': elapsed, 'accepted_steps': sum(r['accepted'] for r in records),
                                     'first_last_steps': [records[0], records[-1]],
                                     'trainer_state': trainer.state_dict()}
        print(json.dumps({'condition': name, 'before': before['heads']['language']['loss'],
                          'after': after['heads']['language']['loss'], 'elapsed_seconds': elapsed}), flush=True)
    # BF16 weights, FP32 state and solves: verify updates survive quantization.
    torch.manual_seed(49878)
    bf16 = HCSNLanguageModel(config, dtype=torch.bfloat16)
    bf16_initial = {k: v.clone() for k, v in bf16.state_dict().items()}
    bf16_trainer = WeightSpaceTrainer(bf16, dataclasses.replace(edit, audit_head_body=True))
    bf16_records = [bf16_trainer.step(x, y) for x, y in batches(train, 4)]
    changed = {k: int(torch.count_nonzero(v.float() - bf16_initial[k].float())) for k, v in bf16.state_dict().items()}
    output['bf16'] = {'accepted_steps': sum(r['accepted'] for r in bf16_records),
                      'actual_nonzero_entries_by_tensor': changed,
                      'all_body_tensors_changed': all(v > 0 for k, v in changed.items() if k.startswith('blocks.')),
                      'records': bf16_records}
    # Floating event inputs are automatically cast to the model's BF16 dtype.
    event = HCSNStem(HCSNConfig(width=16, layers=1, input_dim=8,
                       heads={'future_bits': {'kind': 'mse', 'dim': 8}}, scan_mode='parallel'), dtype=torch.bfloat16)
    x, y = next(batches(train, 1))
    bits = ((x.unsqueeze(-1) >> torch.arange(8)) & 1).float()
    future = ((y.unsqueeze(-1) >> torch.arange(8)) & 1).float()
    event_trainer = WeightSpaceTrainer(event, dataclasses.replace(edit, column_block=16, audit_head_body=True))
    output['bf16_event_auto_cast'] = event_trainer.step(bits, {'future_bits': HeadTarget(future, provenance='actual_next_byte_bits_interface_test')})
    Path(args.output).write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps({'output': args.output, 'bf16_all_body_tensors_changed': output['bf16']['all_body_tensors_changed'],
                      'bf16_event_accepted': output['bf16_event_auto_cast']['accepted']}, indent=2), flush=True)


if __name__ == '__main__':
    main()
