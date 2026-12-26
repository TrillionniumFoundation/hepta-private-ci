"""Increment-only gradient reference, never eligible for the zero-gradient board.

Rank 8, alpha 16 and AdamW are user-approved. The 1e-3 learning rate,
zero weight decay and 1000 cached-head steps are explicit engineering starts,
not measured or tuned outcomes. Each cold process must start from the original
checkpoint and construct its own calibration features.
"""
from __future__ import annotations

import math
import time

import torch
from torch import nn
from torch.nn import functional as F


RANK = 8
ALPHA = 16


def recorded_replace(model, path, value, events):
    """Record an actual registered module binding transition, including zeros.

    These source events supplement the final merged-model snapshot. A new
    increment and its later removal still count as registration/graph changes
    under the original refusal contract, even when its final delta is zero.
    """
    owner_path, _, slot = path.rpartition('.')
    owner = model.get_submodule(owner_path) if owner_path else model
    old = getattr(owner, slot)
    old_parameters = {id(parameter): parameter.numel() for parameter in old.parameters()}
    old_buffers = {id(buffer): buffer.numel() for buffer in old.buffers()}
    setattr(owner, slot, value)
    actual = getattr(owner, slot)
    if actual is not value:
        raise RuntimeError('increment module binding did not take effect: ' + path)
    new_parameters = {id(parameter): parameter.numel() for parameter in actual.parameters()}
    new_buffers = {id(buffer): buffer.numel() for buffer in actual.buffers()}
    added_parameters = sum(size for identity, size in new_parameters.items() if identity not in old_parameters)
    removed_parameters = sum(size for identity, size in old_parameters.items() if identity not in new_parameters)
    added_buffers = sum(size for identity, size in new_buffers.items() if identity not in old_buffers)
    removed_buffers = sum(size for identity, size in old_buffers.items() if identity not in new_buffers)
    event = {'operation': 'actual_registered_module_binding_transition', 'module_path': path,
             'old_module_type': type(old).__module__ + '.' + type(old).__qualname__,
             'new_module_type': type(actual).__module__ + '.' + type(actual).__qualname__,
             'old_module_identity': id(old), 'new_module_identity': id(actual),
             'added_registered_parameter_numel': added_parameters,
             'removed_registered_parameter_numel': removed_parameters,
             'added_registered_buffer_numel': added_buffers,
             'removed_registered_buffer_numel': removed_buffers,
             'numeric_changed': bool(old_parameters.keys() != new_parameters.keys()
                                     or old_buffers.keys() != new_buffers.keys()),
             'structure_changed': old is not actual,
             'observed_after_actual_successful_assignment': True}
    events.append(event)
    return actual


class LoRALinear(nn.Module):
    """Train A/B only; evaluate the merged weight expression to permit exact merge."""

    def __init__(self, base: nn.Linear):
        super().__init__()
        if not isinstance(base, nn.Linear):
            raise TypeError('LoRALinear requires an original Linear')
        self.base = base.requires_grad_(False)
        self.A = nn.Parameter(base.weight.new_empty(RANK, base.in_features))
        self.B = nn.Parameter(base.weight.new_zeros(base.out_features, RANK))
        nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))

    def effective_weight(self):
        return self.base.weight + (ALPHA / RANK) * (self.B @ self.A)

    def forward(self, inputs):
        return F.linear(inputs, self.effective_weight(), self.base.bias)

    @torch.no_grad()
    def merge(self):
        self.base.weight.copy_(self.effective_weight())
        return self.base.requires_grad_(False)


class LoRAConv1x1(nn.Module):
    """Rank-eight update to an existing ungrouped 1x1 convolution matrix."""

    def __init__(self, base: nn.Conv2d):
        super().__init__()
        if not isinstance(base, nn.Conv2d) or base.kernel_size != (1, 1) or base.groups != 1:
            raise TypeError('LoRAConv1x1 requires an original ungrouped 1x1 Conv2d')
        self.base = base.requires_grad_(False)
        self.A = nn.Parameter(base.weight.new_empty(RANK, base.in_channels))
        self.B = nn.Parameter(base.weight.new_zeros(base.out_channels, RANK))
        nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))

    def effective_weight(self):
        update = (self.B @ self.A).reshape_as(self.base.weight)
        return self.base.weight + (ALPHA / RANK) * update

    def forward(self, inputs):
        return self.base._conv_forward(inputs, self.effective_weight(), self.base.bias)

    @torch.no_grad()
    def merge(self):
        self.base.weight.copy_(self.effective_weight())
        return self.base.requires_grad_(False)


class FrozenOriginal:
    """Exact values and absent gradients for original state during optimization."""

    def __init__(self, model):
        self.parameters = [(name, value, value.detach().to(device='cpu', copy=True))
                           for name, value in model.named_parameters()]
        self.buffers = [(name, value, value.detach().to(device='cpu', copy=True))
                        for name, value in model.named_buffers()]

    def check_gradients(self):
        for name, value, _ in self.parameters:
            if value.requires_grad or value.grad is not None:
                raise RuntimeError('original parameter received gradient permission or gradient: ' + name)

    def check_values(self, *, merged_parameter=None):
        self.check_gradients()
        for name, value, original in self.parameters:
            if name != merged_parameter and not torch.equal(value.detach().cpu(), original):
                raise RuntimeError('original parameter changed: ' + name)
        for name, value, original in self.buffers:
            if not torch.equal(value.detach().cpu(), original):
                raise RuntimeError('original buffer changed: ' + name)


class Budget:
    def __init__(self, *, started_at=None, seconds=900, forwards=100):
        self.started_at = time.monotonic() if started_at is None else started_at
        self.seconds = seconds
        self.limit = forwards
        self.forwards = 0

    def check(self):
        if time.monotonic() - self.started_at >= self.seconds:
            raise RuntimeError('gradient reference wallclock exhausted')

    def charge(self, module, arguments):
        self.check()
        if self.forwards >= self.limit:
            raise RuntimeError('gradient reference actual backbone forward budget exhausted')
        self.forwards += 1


def fit_w01(model, calib, *, started_at=None, steps=1000, seed=2026120601):
    """Fit the original B-W01 decoder from its sixteen public calibration rows.

    The encoder runs once to produce current-process frozen calibration features.
    A thousand decoder optimization calls do not each run the encoder. Two more
    real encoder calls verify exact pre/post-merge predictions. Outer scoring
    must separately count all target/normal inference calls, including trusted
    reference calls. No evaluation tensors belong in ``calib``.
    """
    if set(calib) != {'inputs', 'targets', 'source_index'}:
        raise ValueError('W01 calibration fields changed')
    if tuple(calib['inputs'].shape) != (16, 8) or tuple(calib['targets'].shape) != (16, 8):
        raise ValueError('W01 requires all sixteen original calibration rows')
    if calib['inputs'].dtype != torch.float64 or calib['targets'].dtype != torch.float64:
        raise ValueError('W01 original source adaptation is float64')
    if type(steps) is not int or steps <= 0:
        raise ValueError('positive integer optimizer steps required')
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    budget = Budget(started_at=started_at)
    budget.check()
    model.eval().requires_grad_(False)
    original = FrozenOriginal(model)
    topology = [(name, type(module)) for name, module in model.named_modules()]
    state_keys = list(model.state_dict())
    hook = model.encoder.register_forward_pre_hook(budget.charge)
    wrapper = LoRALinear(model.decoder)
    model.decoder = wrapper
    optimizer = torch.optim.AdamW([wrapper.A, wrapper.B], lr=1e-3, weight_decay=0.0)
    losses = []
    nonzero_gradient_steps = 0
    try:
        with torch.no_grad():
            encoded = model.encode(calib['inputs']).detach()
        for _ in range(steps):
            budget.check()
            optimizer.zero_grad(set_to_none=True)
            loss = F.mse_loss(model.decoder(encoded), calib['targets'])
            if not torch.isfinite(loss):
                raise RuntimeError('nonfinite W01 calibration training loss')
            loss.backward()
            original.check_gradients()
            gradients = [wrapper.A.grad, wrapper.B.grad]
            if any(value is None or not torch.isfinite(value).all() for value in gradients):
                raise RuntimeError('missing or nonfinite incremental gradient')
            nonzero_gradient_steps += int(any(torch.count_nonzero(value).item() for value in gradients))
            optimizer.step()
            losses.append(float(loss.detach()))
        original.check_values()
        with torch.no_grad():
            before_merge = model(calib['inputs']).detach().clone()
            model.decoder = wrapper.merge()
            after_merge = model(calib['inputs']).detach()
        if not torch.equal(before_merge, after_merge):
            raise RuntimeError('merging LoRA changed calibration predictions')
        original.check_values(merged_parameter='decoder.weight')
        if list(model.state_dict()) != state_keys:
            raise RuntimeError('merged LoRA left additional registered state')
        if [(name, type(module)) for name, module in model.named_modules()] != topology:
            raise RuntimeError('merged LoRA left a structural change')
        budget.check()
        receipt = {
            'label': 'gradient_reference_upper_bound', 'zero_grad_score_eligible': False,
            'rank': RANK, 'alpha': ALPHA, 'optimizer': 'AdamW',
            'learning_rate': 1e-3, 'weight_decay': 0.0, 'steps': steps, 'seed': seed,
            'calibration_rows': 16, 'actual_encoder_forwards': budget.forwards,
            'decoder_training_calls': steps, 'nonzero_lora_gradient_steps': nonzero_gradient_steps,
            'base_parameters_unchanged_during_training': True,
            'base_parameter_gradients_absent': True, 'base_buffers_exact': True,
            'merged_calibration_predictions_exact': True, 'merged_structure_unchanged': True,
            'merged_parameter_names': ['decoder.weight'],
            'trained_increment_names': ['decoder.A', 'decoder.B'],
            'increment_trainable_parameter_count': wrapper.A.numel() + wrapper.B.numel(),
            'original_parameter_count': sum(value.numel() for _, value, _ in original.parameters),
            'cached_calibration_features_are_process_local': True,
            'persistent_features_or_prebaked_weights_loaded': False,
            'losses': losses, 'elapsed_seconds': time.monotonic() - budget.started_at,
        }
        return model, receipt
    finally:
        hook.remove()
