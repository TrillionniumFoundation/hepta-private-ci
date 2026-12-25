"""Compare independent graphs and retain every selected state, derivative and cost."""
import time

import numpy as np
import torch

import conditional_credit as reference
import conditional_credit_shared as candidate
from path_math import ACTOR, IMAGE, require
from selected_state import named_parameters
from shared_fixtures import forced_batch, replay_batch, restored

ATOL, RTOL = 2e-9, 2e-7


class Evidence:
    def __init__(self):
        self.arrays, self.checks, self.comparisons, self.bit_differences = {}, 0, [], []

    def check(self, condition, name):
        self.checks += 1
        require(condition, name)

    def capture(self, name, value):
        if isinstance(value, torch.Tensor):
            self.arrays[name] = value.detach().cpu().numpy().copy()
            return dict(array=name, shape=list(value.shape), dtype=str(value.dtype))
        if isinstance(value, np.ndarray):
            self.arrays[name] = value.copy()
            return dict(array=name, shape=list(value.shape), dtype=str(value.dtype))
        if isinstance(value, dict):
            return {k: self.capture(name+'/'+str(k), v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [self.capture(name+'/'+str(i), v) for i, v in enumerate(value)]
        return value

    def exact(self, first, second, name):
        self.check(type(first) is type(second), name+'/type')
        if isinstance(first, torch.Tensor):
            self.check(first.dtype == second.dtype and first.shape == second.shape
                       and first.device == second.device
                       and first.detach().numpy().tobytes() == second.detach().numpy().tobytes(), name+'/bytes')
        elif isinstance(first, dict):
            self.check(set(first) == set(second), name+'/keys')
            for key in first:
                self.exact(first[key], second[key], name+'/'+str(key))
        elif isinstance(first, (list, tuple)):
            self.check(len(first) == len(second), name+'/length')
            for i, (left, right) in enumerate(zip(first, second)):
                self.exact(left, right, name+'/'+str(i))
        else:
            self.check(first == second, name+'/value')

    def near(self, first, second, name, kind):
        self.check(first.shape == second.shape and first.dtype == second.dtype == torch.float64
                   and torch.isfinite(first).all() and torch.isfinite(second).all(), name+'/layout')
        a, b = first.detach(), second.detach()
        error, limit = (a-b).abs(), ATOL+RTOL*a.abs()
        record = dict(name=name, kind=kind, max_absolute=float(error.max()),
                      max_error_over_limit=float((error/limit).max()), passed=bool((error <= limit).all()),
                      atol=ATOL, rtol=RTOL)
        self.comparisons.append(record)
        self.bit_differences.append(dict(name=name, coordinates=int(np.count_nonzero(
            a.numpy().view(np.uint64) != b.numpy().view(np.uint64))), total=a.numel()))
        self.check(record['passed'], name+'/tolerance')


def variant(root, case, data, generator, actor, implementation, evidence, trace):
    model, critic, sampling, batches = restored(root, case['state'], generator, actor)
    parameters = named_parameters(model, critic)
    before = {n: p.detach().clone() for n, p in parameters.items()}
    global_before, sampling_before = torch.get_rng_state().clone(), sampling.get_state().clone()
    indices = torch.tensor(case['indices'], dtype=torch.int64)
    inputs, target, label = (data[k][indices] for k in ('x', 'target', 'label'))
    trace.update(stage='before_selected', parameters=before, global_before=global_before, sampling_before=sampling_before,
                 sampling_live=sampling)
    started = time.perf_counter_ns()
    if 'layout' in case:
        batch = forced_batch(model, inputs, label, case['layout'])
    else:
        evidence.check(batches[case['step']-1].tolist() == case['indices'], 'Saved batch schedule')
        batch = replay_batch(model, inputs, sampling, case['record'])
    sampled = time.perf_counter_ns()
    trace.update(stage='before_credit', paths=batch['paths'], work=batch['work'])
    critic_calls, critic_attempts, handles = [], [], []
    trace.update(critic_calls=critic_calls, critic_attempts=critic_attempts)
    layers = {id(layer): name for name, layer in critic.named_modules() if isinstance(layer, torch.nn.Linear)}
    def count(layer, args):
        value = args[0]
        return dict(layer=layers[id(layer)], rows=len(value), input_width=layer.in_features,
                    output_width=layer.out_features, macs=len(value)*layer.in_features*layer.out_features)
    def attempted(layer, args):
        critic_attempts.append(count(layer, args))
    def returned(layer, args, output):
        require(output.shape == (len(args[0]), layer.out_features), 'Critic returned shape')
        critic_calls.append(count(layer, args))
    try:
        for layer in critic.modules():
            if id(layer) in layers:
                handles.extend((layer.register_forward_pre_hook(attempted), layer.register_forward_hook(returned)))
        values = critic(inputs)
    finally:
        for handle in handles:
            handle.remove()
    evidence.exact(critic_calls, critic_attempts, 'All attempted critic Linear calls returned')
    evidence.check(len(critic_calls) == 2 and sum(c['macs'] for c in critic_calls) == len(inputs)*4128,
                   'Actual critic Linear inventory')
    criticized = time.perf_counter_ns()
    credit = implementation.credit_losses(model, batch, target, label, values, 'midpoint_q_integrand', 5.0)
    forwarded = time.perf_counter_ns()
    trace.update(stage='before_backward', credit=credit)
    evidence.exact(credit['model_loss'], -credit['model_surrogate'].mean(), 'Positive model view')
    evidence.exact(credit['critic_loss'], -credit['critic_surrogate'].mean(), 'Positive critic view')
    names = list(parameters)
    model_names = [n for n in names if n.startswith('model.')]
    critic_names = [n for n in names if n.startswith('critic.')]
    evidence.check(len(model_names) == 18 and len(critic_names) == 4, '18+4 partial parameters')
    gradients, unused = {}, []
    for loss, group in ((credit['model_loss'], model_names), (credit['critic_loss'], critic_names)):
        pieces = torch.autograd.grad(loss, [parameters[n] for n in group], allow_unused=True)
        for n, gradient in zip(group, pieces):
            if gradient is None:
                unused.append(n)
                gradient = torch.zeros_like(parameters[n])
            evidence.check(torch.isfinite(gradient).all(), 'Finite partial gradient '+n)
            gradients[n] = gradient.detach()
    backward = time.perf_counter_ns()
    for n, parameter in parameters.items():
        evidence.exact(before[n], parameter.detach(), 'No optimizer/parameter change '+n)
        evidence.check(parameter.grad is None, 'No accumulated parameter grad '+n)
    evidence.exact(global_before, torch.get_rng_state(), 'Global RNG unchanged')
    if 'layout' in case:
        evidence.exact(sampling_before, sampling.get_state(), 'Forced histories consume no RNG')
    calls = credit['calls']
    evidence.exact(calls, credit['attempts'], 'All attempted Linear calls returned')
    evidence.check(sum(c['macs'] for c in calls) == credit['forward_macs']
                   and all(c['macs'] == c['rows']*c['input_width']*c['output_width'] for c in calls), 'Actual MAC arithmetic')
    result = dict(paths=batch['paths'], credit=credit, gradients=gradients, unused=unused, parameters=before,
                  sampled_calls=calls[:batch['sampled_call_count']], cf_calls=calls[batch['sampled_call_count']:],
                  critic_calls=critic_calls, critic_attempts=critic_attempts,
                  global_before=global_before, global_after=torch.get_rng_state().clone(),
                  sampling_before=sampling_before, sampling_after=sampling.get_state().clone(),
                  grid=None if 'table' not in batch else batch['table'],
                  costs=dict(selected_macs=batch['sampled_forward_macs'], cf_macs=credit['credit_forward_macs'],
                             critic_macs=sum(c['macs'] for c in critic_calls), full_tree_calls=0, backward_macs=None),
                  timing_ns=dict(selected=sampled-started, critic=criticized-sampled,
                                 credit=forwarded-criticized, backward=backward-forwarded))
    trace.update(stage='completed', result=result)
    return result


def compare_pair(first, second, evidence):
    for key in ('paths', 'parameters', 'sampled_calls', 'critic_calls', 'global_before', 'global_after',
                'sampling_before', 'sampling_after', 'grid'):
        evidence.exact(first[key], second[key], 'Pair '+key)
    old, new = first['credit'], second['credit']
    evidence.check(len(first['paths']) == len(second['paths']) == len(old['records']) == len(new['records']) == 4,
                   'Four complete lane records')
    for key in ('sampled_forward_macs', 't_prefixes', 'profile', 'risk_aversion', 'full_tree_calls', 'backward_macs'):
        evidence.exact(old[key], new[key], 'Credit '+key)
    for key in ('model_surrogate', 'critic_surrogate', 'model_loss', 'critic_loss'):
        evidence.near(old[key], new[key], key, 'forward')
    rows = set()
    for lane, (a, b) in enumerate(zip(old['records'], new['records'])):
        for key in ('observed', 'base_reward', 'is_t'):
            evidence.exact(a[key], b[key], 'Record '+str(lane)+'/'+key)
        a, b = a['suffix'], b['suffix']
        if a is None or b is None:
            evidence.check(a is b, 'Same absent suffix')
            continue
        rows.update(a['rows'].tolist())
        for key in ('rows', 'weight', 'costs', 'prefix_logp', 'suffix_logp', 'feature', 'text_mass', 'actor_mass', 'profile'):
            evidence.exact(a[key], b[key], 'Suffix '+str(lane)+'/'+key)
        for key in ('image', 'reward'):
            evidence.near(a[key], b[key], 'Suffix '+str(lane)+'/'+key, 'forward')
        evidence.check(a['actual_forward_macs'] == len(a['rows'])*(ACTOR+IMAGE)
                       and b['actual_forward_macs'] == len(b['rows'])*ACTOR, 'Per-lane owned cost')
    n, m = old['t_prefixes'], len(rows)
    evidence.check(new['image_union_rows'].tolist() == sorted(rows) and new['unique_t_rows'] == m, 'Correct union row mapping')
    evidence.check(old['credit_forward_macs'] == 5216*n and new['credit_forward_macs'] == ACTOR*n+IMAGE*m
                   and new['credit_image_forward_macs'] == IMAGE*m and new['credit_actor_forward_macs'] == ACTOR*n, 'Aggregate CF cost')
    for layer, width in (('image_refiner.0', 2880), ('image_refiner.2', 2048)):
        old_calls = [c for c in first['cf_calls'] if c['layer'] == layer]
        new_calls = [c for c in second['cf_calls'] if c['layer'] == layer]
        evidence.check(sum(c['rows'] for c in old_calls) == n and len(new_calls) == int(m > 0)
                       and sum(c['rows'] for c in new_calls) == m
                       and sum(c['macs'] for c in new_calls) == width*m, 'Actual union Linear inventory '+layer)
    evidence.exact([c for c in first['cf_calls'] if c['layer'] == 'linear_actor'],
                   [c for c in second['cf_calls'] if c['layer'] == 'linear_actor'], 'Per-prefix actor call sequence')
    evidence.exact(first['unused'], second['unused'], 'Unused partial-gradient components')
    for name in first['gradients']:
        evidence.near(first['gradients'][name], second['gradients'][name], name, 'gradient')
    return dict(t_prefixes=n, unique_t_rows=m, image_rows_removed=n-m,
                cf_macs_before=5216*n, cf_macs_after=ACTOR*n+IMAGE*m, saving_macs=IMAGE*(n-m))
