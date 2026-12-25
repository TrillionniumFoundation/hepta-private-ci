"""Finite-law expectations of selected surrogates, with independent full graphs."""
import numpy as np
import torch
from complete_diagnostics import complete
from estimators import overlap_surrogate, path_surrogate
from experiment_io import PLAN, initial, npz, state_identity
from path_math import require
from qualification_paths import array, reference_bundle, reference_guards


def gradients(model, value, allow_unused=False):
    named = list(model.named_parameters())
    values = torch.autograd.grad(value, [p for _, p in named], retain_graph=True, allow_unused=True)
    missing = [name for (name, _), grad in zip(named, values, strict=True) if grad is None]
    require(allow_unused or not missing, 'Disconnected total gradient', missing=missing)
    output = {name: torch.zeros_like(p) if g is None else g.detach().clone()
              for (name, p), g in zip(named, values, strict=True)}
    require(all(torch.isfinite(g).all() for g in output.values()), 'Nonfinite qualification gradient')
    return output, missing


def compare_gradients(checks, name, actual, expected):
    require(actual.keys() == expected.keys() and len(actual) == 18, 'Gradient parameter inventory')
    for key in expected:
        checks.numeric(name+'/'+key, actual[key], expected[key], PLAN['gradient_atol'], PLAN['gradient_rtol'])


def _save_gradients(saved, prefix, values):
    saved.update({prefix+'/'+name: array(value) for name, value in values.items()})


def check_gradients(args, bundle, checks):
    seed, model, old, path = (bundle[k] for k in ('seed', 'model', 'reference', 'path'))
    prefix, n = str(seed), len(bundle['x'])
    canonical_model = initial(args.inputs, seed, type(model))
    canonical_before = state_identity(canonical_model)
    checks.condition(prefix+'/third_graph_independent', canonical_before == bundle['before'] and all(
        a.data_ptr() != c.data_ptr() and b.data_ptr() != c.data_ptr()
        for a, b, c in zip(model.parameters(), old.parameters(), canonical_model.parameters(), strict=True)))
    canonical = complete(canonical_model, bundle['x'], bundle['target'], bundle['label'])
    checks.condition(prefix+'/canonical_full_support_smooth', (canonical['minimum_greedy_gap'] > 0).all()
                     and (canonical['minimum_confidence_gap'] > 0).all())
    probability = path['pi_probability'].reshape(n, 320)
    value = bundle['scored']['value'].reshape(n, 320)
    event = path['agrees_with_greedy'].reshape(n, 320).to(value.dtype)
    weight = path['actor_probability_product'].reshape(n, 320)
    greedy_mass = path['token_logp'].exp().reshape(n, 320)*event
    utility, h = (probability*value).sum(-1), (probability*event).sum(-1)
    lower = utility+PLAN['span']*h-PLAN['span']
    for name, observed, expected in (
        ('mass', probability, canonical['mass']), ('greedy_mass', greedy_mass, canonical['greedy_mass']),
        ('actor_product', weight, canonical['actor_probability_product']),
        ('leaf_value', value, canonical['leaf_utility']), ('utility', utility, canonical['stochastic']['utility']),
        ('h', h, canonical['h']), ('h_overlap', (greedy_mass*weight).sum(-1), h),
        ('lower', lower, canonical['lower'])):
        checks.numeric(prefix+'/canonical/'+name, observed, expected, PLAN['objective_atol'])
    checks.numeric(prefix+'/selected_mass_one', probability.sum(-1), torch.ones(n), PLAN['mass_atol'])
    checks.numeric(prefix+'/greedy_mass_one', greedy_mass.sum(-1), torch.ones(n), PLAN['mass_atol'])
    checks.numeric(prefix+'/canonical_old_greedy_support', canonical['agrees_with_greedy'], bundle['ref']['support'])
    checks.condition(prefix+'/same_model_greedy_bound', (lower <= canonical['greedy']['utility']+PLAN['objective_atol']).all())
    flat_p, flat_f = probability.detach().reshape(-1), value.reshape(-1)
    mean_f = utility[:, None].expand(n, 320).reshape(-1)
    mean_augmented = ((probability*(value+PLAN['span']*event)).sum(-1))[:, None].expand(n, 320).reshape(-1)
    objectives = {
        'zero': (flat_p*path_surrogate(path, flat_f)).sum()/n,
        'loo_expectation': (flat_p*path_surrogate(path, flat_f, mean_f)).sum()/n,
        'event_loo_expectation': (flat_p*path_surrogate(path, flat_f, mean_augmented, True)).sum()/n,
        'h_event': (flat_p*event.reshape(-1)*path['pi_logp']).sum()/n,
        'h_greedy_mixed': (greedy_mass.detach().reshape(-1)*overlap_surrogate(path)).sum()/n}
    refs = {name: gradients(old, bundle['ref'][name].mean())[0] for name in ('utility', 'lower', 'h')}
    canonical_refs = {name: gradients(canonical_model, scalar.mean())[0] for name, scalar in (
        ('utility', canonical['stochastic']['utility']), ('lower', canonical['lower']), ('h', canonical['h']))}
    saved = dict(probability=array(probability), greedy_mass=array(greedy_mass), value=array(value),
                 agrees=array(event), actor_product=array(weight))
    for name in refs:
        compare_gradients(checks, prefix+'/canonical_old_gradient/'+name, canonical_refs[name], refs[name])
        _save_gradients(saved, 'old_'+name, refs[name])
        _save_gradients(saved, 'canonical_'+name, canonical_refs[name])
    for name, scalar in objectives.items():
        actual, _ = gradients(model, scalar)
        target = 'h' if name.startswith('h_') else ('lower' if name.startswith('event_') else 'utility')
        compare_gradients(checks, prefix+'/selected_gradient/'+name, actual, refs[target])
        _save_gradients(saved, name, actual)
    parts, unused = {}, {}
    for name, scalar in (
        ('direct', (flat_p*flat_f).sum()/n),
        ('token_score', (flat_p*flat_f.detach()*path['token_logp']).sum()/n),
        ('actor_score', (flat_p*flat_f.detach()*path['actor_logp']).sum()/n)):
        parts[name], unused[name] = gradients(model, scalar, allow_unused=True)
        _save_gradients(saved, name, parts[name])
    combined = {key: sum(component[key] for component in parts.values()) for key in refs['utility']}
    compare_gradients(checks, prefix+'/direct_token_actor_sum', combined, refs['utility'])
    checks.record(dict(kind='component_connectivity', seed=seed, unused_as_exact_zero=unused,
                       detached_outer_mass=True, detached_baseline=True))
    npz(checks.output/f'gradients_{seed}.npz', saved)
    checks.condition(prefix+'/selected_state_unchanged', state_identity(model) == bundle['before'])
    checks.condition(prefix+'/canonical_state_unchanged', state_identity(canonical_model) == canonical_before)
    return dict(reference_gradients=refs, diagnostic_forward_macs=canonical['actual_diagnostic_forward_macs'],
                canonical_work_calls=canonical['work_calls'], component_unused=unused)


def _ordering(ref):
    return dict(p0=ref['tree']['p0'].detach().argsort(-1), pt=ref['tree']['pt'].detach().argsort(-1),
                a0=ref['actions'][0].detach().argmax(-1), at=ref['actions'][1].detach().argmax(-1),
                ai=ref['actions'][2].detach().argmax(-1))


def finite_differences(bundle, analytic, checks):
    """Two fixed steps per tensor; no claim that endpoint guards cover an interval."""
    model, seed = bundle['reference'], bundle['seed']
    original = {name: p.detach().clone() for name, p in model.named_parameters()}
    order = _ordering(bundle['ref'])
    rng = np.random.default_rng(seed+PLAN['direction_seed_offset'])
    directions, observations, comparisons = {}, [], 0
    try:
        for name, parameter in model.named_parameters():
            raw = rng.integers(0, 2, size=tuple(parameter.shape))*2-1
            direction = torch.from_numpy(raw.astype(np.float64)/np.sqrt(parameter.numel()))
            directions[name] = array(direction)
            exact = {key: float((grad[name]*direction).sum()) for key, grad in analytic.items() if key != 'h'}
            for step in PLAN['difference_steps']:
                sides = []
                for sign in (-1, 1):
                    try:
                        with torch.no_grad():
                            parameter.copy_(original[name]+sign*step*direction)
                            point = reference_bundle(model, bundle['x'], bundle['target'], bundle['label'])
                        tag = f'{seed}/difference/{name}/{step}/{sign}'
                        reference_guards(point, checks, tag)
                        checks.condition(tag+'/positive_history_mass', (point['mass'] > 0).all()
                                         and torch.isfinite(point['mass']).all())
                        current = _ordering(point)
                        checks.condition(tag+'/same_endpoint_order', all(torch.equal(current[k], v) for k, v in order.items()))
                        checks.condition(tag+'/same_endpoint_greedy_support', torch.equal(point['support'], bundle['ref']['support']))
                        sides.append({key: float(point[key].mean()) for key in ('utility', 'lower')})
                    finally:
                        with torch.no_grad():
                            parameter.copy_(original[name])
                for objective in ('utility', 'lower'):
                    difference = (sides[1][objective]-sides[0][objective])/(2*step)
                    checks.numeric(f'{seed}/difference/{name}/{step}/{objective}', difference, exact[objective],
                                   PLAN['difference_atol'], PLAN['difference_rtol'])
                    comparisons += 1
                    observations.append(dict(parameter=name, step=step, objective=objective,
                        minus=sides[0][objective], plus=sides[1][objective], difference=difference,
                        analytic=exact[objective], only_endpoint_order_was_checked=True))
    finally:
        with torch.no_grad():
            for name, parameter in model.named_parameters():
                parameter.copy_(original[name])
    checks.condition(f'{seed}/finite_difference_count', comparisons == 72)
    checks.condition(f'{seed}/reference_state_restored', state_identity(model) == bundle['reference_before'])
    npz(checks.output/f'directions_{seed}.npz', directions)
    checks.record(dict(kind='finite_difference_values', seed=seed, comparisons=comparisons, values=observations))
    return dict(comparisons=comparisons, perturbed_full_tree_forwards=72, optimizer_updates=0)
