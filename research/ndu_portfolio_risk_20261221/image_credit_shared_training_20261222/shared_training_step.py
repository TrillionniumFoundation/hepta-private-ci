"""Same partial-gradient update with one live correct-image graph per union row."""
import copy
import time

import torch

from conditional_credit_shared import credit_losses, draw_batch
from selected_risk import complete_zero_gradients, leaf_indices
from selected_state import named_parameters


def update(model, critic, optimizer, sampling, data, indices, step, trace, budget_hook):
    inputs, targets, labels = (data[name][indices] for name in ('x', 'target', 'label'))
    parameters = named_parameters(model, critic)
    if len(parameters) != 22:
        raise ValueError('Expected 18 model and 4 critic tensors')
    trace.update(stage='before_forward', rng_before=sampling.get_state().clone(), indices=indices.copy())
    optimizer.zero_grad(set_to_none=True)
    guarded = copy.copy(model)
    def forbidden(*args, **kwargs):
        raise AssertionError('Credit update entered a complete tree')
    guarded.tree = guarded.action_probabilities = forbidden
    started = time.perf_counter_ns()
    batch = draw_batch(guarded, inputs, 4, sampling, 'iid_grid')
    sampled = time.perf_counter_ns()
    trace.update(stage='before_credit', work=batch['work'])
    values = critic(inputs)
    critic_finished = time.perf_counter_ns()
    credit = credit_losses(guarded, batch, targets, labels, values, 'midpoint_q_integrand', 5.0)
    forwarded = time.perf_counter_ns()
    n, m = credit['t_prefixes'], credit['unique_t_rows']
    if not (0 <= m <= min(n, len(inputs)) and credit['credit_forward_macs'] == 288*n+4928*m
            and credit['credit_actor_forward_macs'] == 288*n and credit['credit_image_forward_macs'] == 4928*m):
        raise AssertionError('Shared-image returned-work cost differs')
    records = credit['records']
    summary = dict(reward=torch.stack([x['observed']['value'] for x in records], -1),
                   log_probability=torch.stack([x['path']['pi_logp'] for x in records], -1),
                   leaf=torch.stack([leaf_indices(x['path']) for x in records], -1),
                   route=torch.stack([x['path']['route'] for x in records], -1),
                   token=torch.stack([x['path']['token'] for x in records], -1),
                   inference_macs=torch.stack([x['path']['inference_macs'] for x in records], -1),
                   cells=batch['table']['cells'])
    trace.update(stage='before_backward', batch=summary, credit=credit)
    hook_start = time.perf_counter_ns()
    budget_hook(credit['forward_macs']+len(inputs)*4128, trace['rng_before'])
    hook_ns = time.perf_counter_ns()-hook_start
    backward_start = time.perf_counter_ns()
    (credit['model_loss']+credit['critic_loss']).backward()
    backward_finished = time.perf_counter_ns()
    unused = [name for name, parameter in parameters.items() if parameter.grad is None]
    complete_zero_gradients(parameters.values())
    gradients = {name: float(parameter.grad.detach().abs().max()) for name, parameter in parameters.items()}
    validated = time.perf_counter_ns()
    trace['stage'] = 'optimizer_entered'
    optimizer.step()
    optimized = time.perf_counter_ns()
    clocks = {name: float(optimizer.state[parameter]['step']) for name, parameter in parameters.items()}
    if any(value != step for value in clocks.values()):
        raise ValueError('Adam clocks differ from completed updates')
    for parameter in parameters.values():
        if (not bool(torch.isfinite(parameter).all()) or any(not bool(torch.isfinite(optimizer.state[parameter][key]).all())
                                                          for key in ('exp_avg', 'exp_avg_sq'))):
            raise FloatingPointError('Nonfinite parameters or Adam moment')
    checked = time.perf_counter_ns()
    trace.update(stage='update_completed', rng_after=sampling.get_state().clone())
    suffixes = [record['suffix'] for record in records if record['suffix'] is not None]
    row = dict(model_loss=float(credit['model_loss'].detach()), critic_loss=float(credit['critic_loss'].detach()),
               surrogate_values_are_not_expected_utility=True, mean_sampled_reward=float(summary['reward'].detach().mean()),
               sampled_forward_macs=credit['sampled_forward_macs'], credit_forward_macs=credit['credit_forward_macs'],
               generator_actor_forward_macs=credit['forward_macs'], critic_forward_macs=len(inputs)*4128,
               inference_macs_sum=int(summary['inference_macs'].sum()), t_prefixes=n, unique_t_rows=m,
               credit_actor_forward_macs=credit['credit_actor_forward_macs'],
               credit_image_forward_macs=credit['credit_image_forward_macs'],
               removed_image_rows=n-m, avoided_duplicate_image_macs=4928*(n-m),
               unshared_reference_credit_macs=5216*n,
               correct_ti_samples=int(((summary['route'] == 2) & (summary['token'] == labels[:, None])).sum()),
               positive_correct_ti_weights=sum(int((suffix['weight'][:, 1] > 0).sum()) for suffix in suffixes),
               positive_p_zero_q=sum(int(suffix[key]['positive_p_zero_q'].sum()) for suffix in suffixes
                                     for key in ('text_mass', 'actor_mass')),
               route_counts=torch.bincount(summary['route'].flatten(), minlength=5).tolist(),
               unused_gradient_names=unused, gradient_max_absolute=gradients, adam_clocks=clocks,
               sampled_forward_ns=sampled-started, critic_forward_ns=critic_finished-sampled,
               credit_forward_ns=forwarded-critic_finished, forward_ns=forwarded-started,
               sampling_table_ns=batch['sampling_ns'], categorical_choice_ns=sum(x['elapsed_ns'] for x in batch['choice_times']),
               bookkeeping_before_backward_ns=backward_start-forwarded-hook_ns, matched_checkpoint_hook_ns=hook_ns,
               backward_ns=backward_finished-backward_start, gradient_validation_ns=validated-backward_finished,
               optimizer_ns=optimized-validated, state_validation_ns=checked-optimized,
               full_tree_calls=0, backward_macs=None)
    row['forward_excluding_table_and_choice_ns'] = row['forward_ns']-row['sampling_table_ns']-row['categorical_choice_ns']
    if row['forward_excluding_table_and_choice_ns'] < 0:
        raise AssertionError('Nested timing inventory differs')
    return row, summary


def hex_values(value):
    if isinstance(value, list):
        return [hex_values(item) for item in value]
    return float(value).hex()


def draw_record(step, indices, summary, trace):
    record = dict(step=step, indices=indices.tolist(),
                  rng_before_hex=trace['rng_before'].numpy().tobytes().hex(),
                  rng_after_hex=trace['rng_after'].numpy().tobytes().hex(),
                  calls=trace['credit']['calls'], attempts=trace['credit']['attempts'], credit=[],
                  image_union_rows=trace['credit']['image_union_rows'].tolist(),
                  unique_t_rows=trace['credit']['unique_t_rows'])
    for key, value in summary.items():
        record[key+('_hex' if value.dtype == torch.float64 else '')] = (
            hex_values(value.detach().tolist()) if value.dtype == torch.float64 else value.tolist())
    for lane, row in enumerate(trace['credit']['records']):
        suffix = row['suffix']
        if suffix is not None:
            record['credit'].append(dict(lane=lane, rows=suffix['rows'].tolist(), costs=suffix['costs'].tolist(),
                weight_hex=hex_values(suffix['weight'].tolist()), reward_hex=hex_values(suffix['reward'].detach().tolist()),
                prefix_logp_hex=hex_values(suffix['prefix_logp'].detach().tolist()),
                suffix_logp_hex=hex_values(suffix['suffix_logp'].detach().tolist()),
                text_counts=suffix['text_mass']['counts'].tolist(), actor_counts=suffix['actor_mass']['counts'].tolist(),
                text_positive_p_zero_q=suffix['text_mass']['positive_p_zero_q'].tolist(),
                actor_positive_p_zero_q=suffix['actor_mass']['positive_p_zero_q'].tolist()))
    return record
