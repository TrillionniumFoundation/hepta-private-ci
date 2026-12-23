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


def original_grid_measure(path, grid_size=1 << 52, audit_sink=None):
    """Declared common-prefix finite reference tree; not an arbitrary batched program law."""
    count_rows = len(path['token'])
    require(count_rows == 320, 'Reference requires the fixed complete forced-history menu')
    history = [()] * count_rows
    individual, common = [Fraction(1)] * count_rows, [Fraction(1)] * count_rows
    nodes, coherent, zero_selected = {}, True, 0
    def pair(value):
        return dict(numerator=value.numerator, denominator=value.denominator)
    def count(bound):
        value = grid_size*Fraction.from_float(bound)-Fraction(1, 2)
        return min(grid_size, max(0, -((-value.numerator)//value.denominator)))
    for draw in path['draws']:
        p = draw['probabilities'].detach()
        cdf = p.cumsum(-1); cdf = cdf/cdf[:, -1:]
        lower_cdf = torch.cat((torch.zeros_like(cdf[:, :1]), cdf[:, :-1]), -1)
        positive = p > 0
        require(((cdf-lower_cdf)[positive] > 0).all()
                and ((cdf-lower_cdf)[~positive] == 0).all(), 'Reference CDF support vanished')
        for row, chosen, probabilities, logp, bounds in zip(
                draw['rows'].tolist(), draw['index'].tolist(), p.tolist(),
                draw['log_probabilities'].detach().tolist(), cdf.tolist()):
            key = (history[row], draw['kind'])
            endpoints = [0]+[count(v) for v in bounds]
            local = [Fraction(b-a, grid_size) for a, b in zip(endpoints, endpoints[1:])]
            require(sum(local) == 1 and min(local) >= 0, 'Local midpoint partition')
            bits = dict(probabilities=[v.hex() for v in probabilities],
                        log_probabilities=[v.hex() for v in logp], cdf=[v.hex() for v in bounds])
            if key not in nodes:
                nodes[key] = dict(prefix=[list(v) for v in history[row]], kind=draw['kind'],
                    first_row=row, first_bits=bits, first_cells=endpoints, rows=[],
                    differences=[], max_cdf_difference=Fraction(0))
            node = nodes[key]; node['rows'].append(row)
            reference = [float.fromhex(v) for v in node['first_bits']['cdf']]
            require(len(reference) == len(bounds), 'Same-prefix categorical dimension')
            delta = max(abs(Fraction.from_float(a)-Fraction.from_float(b))
                        for a, b in zip(bounds, reference))
            node['max_cdf_difference'] = max(node['max_cdf_difference'], delta)
            coherent &= all(abs(a-b) <= 2e-13+2e-11*abs(b) for a, b in zip(bounds, reference))
            coherent &= [v > 0 for v in probabilities] == [
                float.fromhex(v) > 0 for v in node['first_bits']['probabilities']]
            if bits != node['first_bits']:
                node['differences'].append(dict(row=row, bits=bits, cells=endpoints,
                    max_cdf_difference=pair(delta)))
            individual[row] *= local[chosen]
            prefix_cells = node['first_cells']
            factor = Fraction(prefix_cells[chosen+1]-prefix_cells[chosen], grid_size)
            zero_selected += int(factor == 0)
            common[row] *= factor
            history[row] += ((draw['kind'], chosen),)
    maximum = max(node['max_cdf_difference'] for node in nodes.values())
    for node in nodes.values():
        node['max_cdf_difference'] = pair(node['max_cdf_difference'])
    audit = dict(scope='declared common-prefix finite reference tree', representative='first row in frozen forced order',
        zero_leaf_renormalization=True, kernel_nodes=len(nodes), coherent_with_existing_law_tolerance=coherent,
        law_atol=2e-13, law_rtol=2e-11, exact_common_mass=pair(sum(common)),
        original_leafwise_mass=pair(sum(individual)), original_leafwise_residual=pair(sum(individual)-1),
        original_leafwise_vector=[pair(v) for v in individual], common_vector=[pair(v) for v in common],
        maximum_cdf_difference=pair(maximum), nodes=list(nodes.values()))
    if audit_sink is not None:
        audit_sink(audit)
    require(coherent, 'Repeated mathematical prefix exceeds unchanged law tolerance')
    require(len(nodes) == 141 and sum(common) == 1, 'Exact common-prefix finite-tree mass')
    return dict(mass=torch.tensor([float(v) for v in common], dtype=torch.float64),
                exact=common, zero_selected_factors=zero_selected, audit=audit)

def original_integrand(model, critic, batch, target, label, gamma, audit_sink=None):
    path = batch['paths'][0]
    reward = score(path, target.repeat(320, 1), label.repeat(320))['value']
    v = critic(batch['input'].repeat(320, 1))
    coefficient = reference_psi(reward.detach(), v.detach(), gamma)
    weight = torch.ones_like(reward) if gamma == 0 else (-gamma*(reward.detach()-v.detach())).exp()
    model_row = weight*reward+coefficient*path['pi_logp']
    critic_row = v+reference_psi(reward.detach(), v, gamma)
    measure = original_grid_measure(path, audit_sink=audit_sink)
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
