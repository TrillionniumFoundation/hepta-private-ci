"""Independent full-law and original-integrand qualification references, never training."""
import copy
from fractions import Fraction
import math
import numpy as np
import torch
from model import JointLowCost
from path_math import Work, require, score
from selected_paths import draft, forced_menu, rollout
from selected_risk import leaf_indices
from selected_state import named_parameters
from torch_objective import ConditionalCritic


def instance(generator, actor, snapshot):
    with torch.random.fork_rng(devices=[]):
        model = JointLowCost(generator, actor)
        model.set_arm('joint')
        critic = ConditionalCritic().to(dtype=torch.float64)
    named = named_parameters(model, critic)
    require(len(named) == 22 and len(set(map(id, named.values()))) == 22, 'Independent parameter ownership')
    require(set(snapshot) == set(named), 'Snapshot parameter inventory')
    with torch.no_grad():
        for name, value in named.items():
            array = snapshot[name]
            require(array.dtype == np.float64 and array.shape == tuple(value.shape)
                    and np.isfinite(array).all(), 'Snapshot parameter shape/dtype')
            value.copy_(torch.from_numpy(array.copy()))
    return model, critic


def gradients(value, model, critic):
    parameters = named_parameters(model, critic)
    rows = torch.autograd.grad(value, tuple(parameters.values()), allow_unused=True)
    result = {name: torch.zeros_like(p) if row is None else row.detach().clone()
              for (name, p), row in zip(parameters.items(), rows)}
    require(all(torch.isfinite(row).all() for row in result.values()), 'Reference nonfinite gradient')
    return result


def reference_psi(reward, critic, gamma):
    return reward-critic if gamma == 0 else (1-(-gamma*(reward-critic)).exp())/gamma


def full_p(model, critic, x, target, label, gamma):
    observed, calls = copy.copy(model), []
    original = model.linear
    def counted(name, value):
        result = original(name, value)
        calls.append(dict(layer=name, rows=math.prod(value.shape[:-1]),
                          macs=math.prod(value.shape[:-1])*value.shape[-1]*result.shape[-1]))
        return result
    observed.linear = counted
    tree = observed.tree(x)
    actions = model.action_probabilities(tree)
    for name in ('x0', 'xt', 'xi'):
        calls.append(dict(layer='actor/'+name, rows=math.prod(tree[name].shape[:-1]),
                          macs=math.prod(tree[name].shape[:-1])*288))
    mass = model.terminal_mass(tree, actions)
    reward = model.flat_rewards(tree, target, label)-5e-6*model.costs
    require(torch.isfinite(mass).all() and (mass > 0).all()
            and ((mass.sum(-1)-1).abs() <= 2e-13).all()
            and torch.isfinite(reward).all(), 'Dense law support/return')
    v = critic(x)[:, None]
    model_value = (mass*reference_psi(reward, v.detach(), gamma)).sum()
    critic_value = (v[:, 0]+(mass.detach()*reference_psi(reward.detach(), v, gamma)).sum(-1)).sum()
    require(sum(c['macs'] for c in calls) == len(x)*646432, 'Dense reference work inventory')
    return dict(value=model_value+critic_value, mass=mass.detach().flatten(),
                reward=reward.detach().flatten(), calls=calls, forward_macs=sum(c['macs'] for c in calls),
                full_tree_calls=1, critic_forward_macs=len(x)*4128)


def forced_batch(model, x):
    require(x.shape == (1, 128), 'One-input finite history comparison')
    forced, metadata = forced_menu()
    work = Work(model)
    shared = draft(model, x.repeat(320, 1), work)
    path = rollout(model, shared, work, forced=forced, mode='forced')
    require(torch.equal(leaf_indices(path), metadata['leaf'])
            and torch.equal(path['route'], metadata['route']) and work.macs == 4029760,
            'Forced full-history identity/actual work')
    return dict(shared=shared, work=work, paths=[path], consumed=False, scheme='forced_qualification',
                sampled_forward_macs=work.macs, sampled_call_count=len(work.calls))


def original_grid_measure(path, grid_size=1 << 52):
    """Reference applies Fraction to the saved rounded CDF and counts each selected bin."""
    probability = [Fraction(1)]*len(path['token'])
    zero_selected = 0
    for draw in path['draws']:
        cdf = draw['probabilities'].detach().cumsum(-1)
        cdf = cdf/cdf[:, -1:]
        lower_cdf = torch.cat((torch.zeros_like(cdf[:, :1]), cdf[:, :-1]), -1)
        positive = draw['probabilities'].detach() > 0
        require(((cdf-lower_cdf)[positive] > 0).all()
                and ((cdf-lower_cdf)[~positive] == 0).all(), 'Reference CDF support vanished')
        for row, chosen, boundaries in zip(draw['rows'].tolist(), draw['index'].tolist(), cdf.tolist()):
            lower = Fraction(0) if chosen == 0 else Fraction.from_float(boundaries[chosen-1])
            upper = Fraction.from_float(boundaries[chosen])
            def count(bound):
                v = grid_size*bound-Fraction(1, 2)
                return min(grid_size, max(0, (v.numerator+v.denominator-1)//v.denominator))
            mass = Fraction(count(upper)-count(lower), grid_size)
            zero_selected += int(mass == 0)
            probability[row] *= mass
    require(sum(probability) == 1, 'Exact finite-grid full-law mass')
    return dict(mass=torch.tensor([float(v) for v in probability], dtype=torch.float64),
                exact=probability, zero_selected_factors=zero_selected)


def original_integrand(model, critic, batch, target, label, gamma):
    path = batch['paths'][0]
    reward = score(path, target.repeat(320, 1), label.repeat(320))['value']
    v = critic(batch['input'].repeat(320, 1))
    coefficient = reference_psi(reward.detach(), v.detach(), gamma)
    weight = torch.ones_like(reward) if gamma == 0 else (-gamma*(reward.detach()-v.detach())).exp()
    model_row = weight*reward+coefficient*path['pi_logp']
    critic_row = v+reference_psi(reward.detach(), v, gamma)
    measure = original_grid_measure(path)
    return dict(value=(measure['mass']*(model_row+critic_row)).sum(), measure=measure,
                forward_macs=batch['sampled_forward_macs'], critic_forward_macs=320*4128)


def image_t_component(out, mass, model, critic_value, label, gamma):
    """Moment of the T-first image-parameter component only, not all-model covariance."""
    row = out['records'][0]
    suffix = row['suffix']
    params = [p for name, p in model.named_parameters() if 'image_refiner__' in name]
    require(len(params) == 4 and suffix is not None, 'T image block inventory')
    reward = suffix['reward'][0, 1]
    require(torch.equal(suffix['reward'][:, 1], reward.expand(len(suffix['rows']))),
            'Current image function must be independent of the initial token')
    derivative = torch.autograd.grad(reward, params, retain_graph=True)
    weight = 1.0 if gamma == 0 else float((-gamma*(reward.detach()-critic_value.detach())).exp())
    squared_norm = sum(float(g.square().sum()) for g in derivative)*weight**2
    path = row['path']
    selected_correct = (path['route'] == 2) & (path['token'] == label)
    event_mass = float(mass[selected_correct].sum())
    conditional = torch.zeros_like(mass).index_copy(0, suffix['rows'], suffix['weight'][:, 1])
    rb_mean = float((mass*conditional).sum())
    second_old, second_new = event_mass*squared_norm, float((mass*conditional.square()).sum())*squared_norm
    return dict(event_mass=event_mass, rb_event_mean=rb_mean, image_direction_squared_norm=squared_norm,
                variance_old=second_old-event_mass**2*squared_norm,
                variance_conditioned=second_new-rb_mean**2*squared_norm,
                t_prefix_mass=float(mass[row['is_t']].sum()))
