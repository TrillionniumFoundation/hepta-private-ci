"""Saved-snapshot full model/critic gradient and T-image component qualification."""
import json
import time
import numpy as np
import torch
from conditional_credit import credit_losses
from credit_reference import (forced_batch, full_p, gradients, image_t_component,
                              instance, original_grid_measure, original_integrand)
from path_math import require, score

ATOL, RTOL = 2e-9, 2e-7


def compare(saved, expected, output, stem, journal):
    require(set(saved) == set(expected) and len(saved) == 22, 'Full gradient tensor inventory')
    arrays = {side+'::'+name: value.numpy() for side, values in
              (('candidate', saved), ('reference', expected)) for name, value in values.items()}
    with (output/(stem+'.npz')).open('xb') as stream:
        np.savez_compressed(stream, **arrays)
    for name in saved:
        error = (saved[name]-expected[name]).abs()
        bound = ATOL+RTOL*expected[name].abs()
        row = dict(case=stem, tensor=name, max_absolute=float(error.max()),
                   max_error_over_bound=float((error/bound).max()),
                   candidate_norm=float(saved[name].norm()), reference_norm=float(expected[name].norm()),
                   passed=bool((error <= bound).all()))
        journal.write(json.dumps(row, sort_keys=True)+'\n'); journal.flush()
        require(row['passed'], 'Conditional full-gradient mismatch', candidate=saved[name], reference=expected[name])


def run_means(data, generator, actor, snapshots, output, state):
    rows, work = [], []
    with (output/'gradient_checks.jsonl').open('x') as journal, (output/'common_kernel_checks.jsonl').open('x') as kernels:
        def record_kernel(side, audit):
            row = dict(checkpoint=checkpoint, input_index=position, gamma=gamma, side=side, **audit)
            kernels.write(json.dumps(row, sort_keys=True)+'\n'); kernels.flush()
            state['last_kernel_audit'] = row
        for checkpoint, snapshot in snapshots.items():
            for position in (357, 8):
                x, target, label = (data[k][position:position+1] for k in ('x', 'target', 'label'))
                for gamma in (0, 1, 5):
                    state.update(checkpoint=checkpoint, input_index=position, gamma=gamma, profile='ideal_p_reference')
                    model, critic = instance(generator, actor, snapshot)
                    start = time.perf_counter_ns()
                    ref = full_p(model, critic, x, target, label, gamma)
                    forward_ns = time.perf_counter_ns()-start
                    start = time.perf_counter_ns()
                    reference_p = gradients(ref['value'], model, critic)
                    work.append(dict(scope='full_p_reference', forward_macs=ref['forward_macs'],
                                     critic_macs=ref['critic_forward_macs'], forward_ns=forward_ns,
                                     backward_ns=time.perf_counter_ns()-start))
                    for profile in ('ideal_p', 'midpoint_q_integrand'):
                        state['profile'] = profile
                        if profile == 'midpoint_q_integrand':
                            model, critic = instance(generator, actor, snapshot)
                            start = time.perf_counter_ns()
                            original = forced_batch(model, x)
                            state['active_work'] = original['work']
                            original['input'] = x
                            ref_q = original_integrand(model, critic, original, target, label, gamma,
                                audit_sink=lambda audit: record_kernel('reference', audit))
                            forward_ns = time.perf_counter_ns()-start
                            start = time.perf_counter_ns()
                            expected = gradients(ref_q['value'], model, critic)
                            work.append(dict(scope='original_q_integrand_reference', forward_macs=ref_q['forward_macs'],
                                             critic_macs=ref_q['critic_forward_macs'], forward_ns=forward_ns,
                                             backward_ns=time.perf_counter_ns()-start))
                        else:
                            expected = reference_p
                        model, critic = instance(generator, actor, snapshot)
                        start = time.perf_counter_ns()
                        batch = forced_batch(model, x)
                        state['active_work'] = batch['work']
                        path = batch['paths'][0]
                        mass = (path['pi_probability'].detach() if profile == 'ideal_p' else
                                original_grid_measure(path, audit_sink=lambda audit: record_kernel('candidate', audit))['mass'])
                        v = critic(x.repeat(320, 1))
                        rng = torch.get_rng_state().clone()
                        out = credit_losses(model, batch, target.repeat(320, 1), label.repeat(320), v, profile, gamma)
                        require(torch.equal(torch.get_rng_state(), rng), 'Credit construction consumed global RNG')
                        require(out['sampled_forward_macs'] == 4029760 and out['credit_forward_macs'] == 1043200
                                and out['forward_macs'] == 5072960 and out['t_prefixes'] == 200,
                                'Candidate forced-work counts')
                        require(torch.equal(out['model_loss'], -out['model_surrogate'].mean())
                                and torch.equal(out['critic_loss'], -out['critic_surrogate'].mean()),
                                'Exposed surrogate views differ from original loss')
                        observed = score(path, target.repeat(320, 1), label.repeat(320))
                        if profile == 'ideal_p':
                            require(torch.allclose(mass, ref['mass'], atol=2e-13, rtol=2e-11)
                                    and torch.allclose(observed['value'], ref['reward'], atol=2e-13, rtol=2e-11),
                                    'Old softmax/canonical log-softmax law or payoff differs')
                        forward_ns = time.perf_counter_ns()-start
                        start = time.perf_counter_ns()
                        moments = image_t_component(out, mass, model, v[0], label[0], gamma)
                        state['last_moments'] = moments
                        moment_backward_ns = time.perf_counter_ns()-start
                        require(abs(moments['event_mass']-moments['rb_event_mean']) <= 3e-13,
                                'Image component mean changed')
                        tolerance = 2e-10*(1+abs(moments['variance_old']))
                        require(moments['variance_conditioned'] <= moments['variance_old']+tolerance
                                and moments['variance_conditioned'] >= -tolerance, 'Image component variance identity')
                        original_cost = float((mass*path['inference_macs']).sum())+4128
                        conditional_cost = original_cost+5216*moments['t_prefix_mass']
                        moments.update(original_one_draw_forward_cost=original_cost,
                                       conditional_one_draw_forward_cost=conditional_cost,
                                       original_variance_times_cost=moments['variance_old']*original_cost,
                                       conditional_variance_times_cost=moments['variance_conditioned']*conditional_cost,
                                       scope='T-first image-parameter component only; IID single-draw MAC diagnostic')
                        start = time.perf_counter_ns()
                        total = (mass*(out['model_surrogate'][:, 0]+out['critic_surrogate'][:, 0])).sum()
                        actual = gradients(total, model, critic)
                        backward_ns = time.perf_counter_ns()-start
                        stem=f'{checkpoint}_{position}_beta{gamma}_{profile}'
                        compare(actual, expected, output, stem, journal)
                        work.append(dict(scope='conditional_'+profile, forward_macs=out['forward_macs'],
                                         critic_macs=320*4128, forward_ns=forward_ns, backward_ns=backward_ns,
                                         moment_backward_ns=moment_backward_ns,
                                         calls=out['calls'], backward_macs=None))
                        rows.append(dict(case=stem, checkpoint=checkpoint, input_index=position, gamma=gamma,
                                         profile=profile, mass_sum=float(mass.sum()), moments=moments,
                                         image_full_mean_norm=sum(float(g.square().sum()) for n, g in actual.items()
                                                                  if 'image_refiner__' in n)**0.5))
    require(len(rows) == 24 and len(work) == 48
            and sum(w['forward_macs'] for w in work) == 177865344
            and sum(w['critic_macs'] for w in work) == 47604096, 'Mean qualification scope')
    state.pop('active_work', None)
    return dict(cases=rows, work=work, gradient_tensor_comparisons=528,
                full_tree_calls=12, forced_selected_histories=11520,
                moment_gradient_calls=24, optimizer_updates=0, common_kernel_records=24, atol=ATOL, rtol=RTOL)
