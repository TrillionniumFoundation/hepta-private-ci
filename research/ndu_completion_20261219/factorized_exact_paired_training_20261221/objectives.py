"""Source-only candidate: retain old J_pi; observe completed forward work.

Frozen dependencies must be verified before this module is imported.
No lower/entropy term enters the sole training loss.
"""
import math
import torch
from shared_objective import shared_complete

FEE, SPAN = 5e-6, 1.04208
FORWARD_MACS = {'dense_joint': 646432, 'shared_joint': 153632}
LEGAL = ([True, True, True], [True, False, True], [True, True, False])


def require(value, message):
    if not bool(value):
        raise ValueError(message)


def _restore(model, snapshots):
    for name, had, previous in reversed(snapshots):
        if had:
            setattr(model, name, previous)
        elif name in model.__dict__:
            delattr(model, name)


def dense_original(model, x, target, label):
    """Call the original objective once; wrappers never change its values."""
    calls, attempts, captured = [], [], {}
    names = ('linear', 'action_probabilities', 'flat_rewards')
    snapshots = [(n, n in model.__dict__, model.__dict__.get(n)) for n in names]
    original = {n: getattr(model, n) for n in names}

    def linear(name, value):
        weight = model.theta[(name+'.weight').replace('.', '__')]
        entry = dict(layer=name, rows=math.prod(value.shape[:-1]), input_width=value.shape[-1],
            output_width=weight.shape[0], macs=math.prod(value.shape[:-1])*value.shape[-1]*weight.shape[0],
            observation_scope='actual_original_linear_method_return')
        attempts.append(entry)
        result = original['linear'](name, value)
        require(result.shape == (*value.shape[:-1], weight.shape[0]), 'Dense Linear shape')
        calls.append(entry)
        return result

    def actions(tree, greedy=False):
        require(greedy is False, 'Dense training requested a changed actor mode')
        rows = [dict(layer='linear_actor', rows=math.prod(tree[k].shape[:-1]), input_width=96,
            output_width=3, macs=math.prod(tree[k].shape[:-1])*288,
            observation_scope='three_frozen_actor_dots_confirmed_at_method_return')
            for k in ('x0', 'xt', 'xi')]
        attempts.extend(rows)
        result = original['action_probabilities'](tree, greedy=False)
        require(len(result) == 3, 'Dense actor inventory')
        calls.extend(rows)
        captured.update(tree=tree, actions=result)
        return result

    def rewards(tree, clean, labels):
        result = original['flat_rewards'](tree, clean, labels)
        captured['leaf_quality'] = result
        return result

    try:
        try:
            model.linear, model.action_probabilities, model.flat_rewards = linear, actions, rewards
            outcome = model.objective(x, target, label, static=False, greedy=False)
        finally:
            _restore(model, snapshots)
        tree, actions = captured['tree'], captured['actions']
        # Diagnostics reuse returned tensors; they add no model forward and no loss term.
        with torch.no_grad():
            chosen = [torch.nn.functional.one_hot(p.argmax(-1), 3).to(p.dtype) for p in actions]
            greedy_mass = model.terminal_mass(tree, chosen)
            gq = (greedy_mass*captured['leaf_quality']).sum(-1)
            gc = (greedy_mass*model.costs).sum(-1)
            h = (outcome['mass']*(greedy_mass > 0)).sum(-1)
            greedy = dict(utility=gq-FEE*gc, quality=gq, macs=gc)
            ordered = [p.sort(-1).values for p in actions]
            gap = torch.stack([(p[..., -1]-p[..., -2]).reshape(len(x), -1).min(-1).values
                              for p in ordered], -1).min(-1).values
            tokens = [tree[k] for k in ('p0', 'pt', 'pit')]
            confidence = torch.stack([p.sort(-1).values.diff(dim=-1).reshape(len(x), -1)
                                      .min(-1).values for p in tokens], -1).min(-1).values
        return dict(stochastic={k: outcome[k] for k in ('utility', 'quality', 'macs')},
            route_probability=outcome['route_mass'], greedy=greedy, mass=outcome['mass'],
            h=h, tv=1-h, lower=outcome['utility'].detach()+SPAN*h-SPAN,
            actor_probabilities=actions, token_probabilities=tokens,
            minimum_greedy_gap=gap, minimum_confidence_gap=confidence,
            work_calls=calls, work_attempts=attempts,
            actual_forward_macs=sum(c['macs'] for c in calls),
            training_loss_is_original_objective=True, diagnostic_gradients_used=False)
    except BaseException as error:
        error.paired_forward_evidence = dict(implementation='dense_joint', calls=list(calls),
            attempts=list(attempts), returned_fields=list(captured),
            partial_actor_dots_before_failed_group_return_not_individually_resolved=True)
        raise


def validate(value, rows, implementation):
    for name in ('utility', 'quality', 'macs'):
        a = value['stochastic'][name]
        require(a.shape == (rows,) and a.dtype == torch.float64 and torch.isfinite(a).all(),
                'Invalid live stochastic '+name)
    mass = value['mass']
    require(mass.shape == (rows, 320) and torch.isfinite(mass).all() and (mass > 0).all()
            and ((mass.sum(-1)-1).abs() <= 2e-13).all(), 'Complete law failed or underflowed')
    for p, legal in zip(value['actor_probabilities'], LEGAL, strict=True):
        mask = torch.tensor(legal, dtype=torch.bool, device=p.device)
        require(torch.isfinite(p).all() and (p[..., mask] > 0).all() and (p[..., ~mask] == 0).all()
                and ((p.sum(-1)-1).abs() <= 2e-13).all(), 'Actor probability failed or underflowed')
    for p in value['token_probabilities']:
        require(torch.isfinite(p).all() and (p > 0).all() and ((p.sum(-1)-1).abs() <= 2e-13).all(),
                'Token probability failed or underflowed')
    q, c = value['stochastic']['quality'], value['stochastic']['macs']
    require((q >= -2e-13).all() and (q <= 1+2e-13).all() and (c >= 0).all() and (c <= 18000).all(),
            'Invalid terminal utility/resource range')
    calls = value['work_calls']
    require(sum(call['macs'] for call in calls) == value['actual_forward_macs']
            == rows*FORWARD_MACS[implementation], 'Actual forward work differs')
    require(sum(c['rows'] for c in calls if c['layer'] == 'linear_actor') == rows*120,
            'All 120 actor states must remain')


def forward(model, x, target, label, implementation):
    require(implementation in FORWARD_MACS, 'Unknown fixed implementation')
    value = None
    try:
        if implementation == 'dense_joint':
            value = dense_original(model, x, target, label)
        else:
            value = shared_complete(model, x, target, label)
            value['route_probability'] = value['stochastic']['route_probability']
        validate(value, len(x), implementation)
        return value
    except BaseException as error:
        if value is not None:
            error.paired_forward_evidence = dict(implementation=implementation,
                calls=value['work_calls'], attempts=value['work_attempts'], value=value)
        raise


def loss(value):
    """Exactly the old scalar objective; H/TV/greedy/lower are not differentiated."""
    return -value['stochastic']['utility'].mean()


def statistics(value):
    """Detached logging only; called outside the measured backward interval."""
    row = {mode: {k: float(v.detach().mean()) for k, v in value[mode].items()
                  if k in ('utility', 'quality', 'macs')} for mode in ('stochastic', 'greedy')}
    row.update({k: float(value[k].detach().mean()) for k in ('h', 'tv', 'lower')})
    row.update(route_probability=value['route_probability'].detach().mean(0).tolist(),
        minimum_greedy_gap=float(value['minimum_greedy_gap'].detach().min()),
        minimum_confidence_gap=float(value['minimum_confidence_gap'].detach().min()),
        forward_macs=value['actual_forward_macs'], work_calls=value['work_calls'],
        work_attempts=value['work_attempts'])
    return row
