"""Canonical finite-law diagnostics; never used to form a selected update.

All 320 histories are retained. TI images depend on the second token j, not
the initial token i; computing its ten distinct images preserves the law and
the live derivative. Actor states after T still enumerate all 100 (i,j) pairs.
The numerical lower value is a deterministic same-model comparison, not a
statistical confidence bound or a guarantee that improving it improves greedy.
"""
import torch
from path_math import (ACTOR, BASE, FEE, IMAGE, ROUTE_COSTS, TEXT, PathFailure, Work,
                       context, distribution, features, finite, legal_actions,
                       require, score)
from selected_paths import draft

WIDTHS = (10, 100, 100, 10, 100)
SPAN = 1.04208
COMPLETE_FORWARD_MACS = 202912


def _repeat(value, width):
    return value[:, None, :].expand(len(value), width, value.shape[-1]).reshape(-1, value.shape[-1])


def _actor(work, ctx, probabilities, token, flags, cost, name):
    shape = token.shape
    ctx, probabilities, token = ctx.reshape(-1, 90), probabilities.reshape(-1, 10), token.reshape(-1)
    used = torch.tensor(flags, dtype=torch.bool).expand(len(token), 2)
    spent = torch.full((len(token),), cost, dtype=torch.int64)
    legal = legal_actions(used, spent)
    feature = features(ctx, probabilities, token, used, spent)
    _, probability = distribution(work.actor(feature), legal, name)
    return probability.reshape(*shape, 3)


def _join(parts):
    return torch.cat([part.reshape(len(part), -1) for part in parts], -1)


def _mass(root, text, image_text, actions):
    first, after_text, after_image = actions
    text_branch = (root*first[..., 1])[..., None]*text
    image_branch = root*first[..., 2]
    return _join((root*first[..., 0], text_branch*after_text[..., 0],
                  text_branch*after_text[..., 2], image_branch*after_image[..., 0],
                  image_branch[..., None]*after_image[..., 1, None]*image_text))


def _valid_mass(value, name, strict):
    finite(value, name)
    require(value.ndim == 2 and value.shape[1] == 320
            and ((value > 0).all() if strict else (value >= 0).all())
            and (value <= 1).all() and ((value.sum(-1)-1).abs() <= 2e-12).all(),
            'Invalid complete history distribution: '+name, mass=value)


def _leaf_quality(image0, image_i, image_ti, token, target, label):
    """Targets enter after the complete target-blind law has been formed."""
    n = len(image0)
    target_rows = target.repeat_interleave(10, 0)
    label_rows = label.repeat_interleave(10, 0)
    token_rows = token.reshape(-1)
    values = []
    for image, cost in ((image0, ROUTE_COSTS[0]), (image_i, ROUTE_COSTS[3]),
                        (image_ti, ROUTE_COSTS[2])):
        path = dict(image=image.reshape(n*10, 64), token=token_rows,
                    inference_macs=torch.full((n*10,), cost, dtype=torch.int64))
        values.append(score(path, target_rows, label_rows))
    root, image, text_image = values
    root_quality = root['quality'].reshape(n, 10)
    image_quality = image['quality'].reshape(n, 10)
    ti_quality = text_image['quality'].reshape(n, 10)
    text_quality = root_quality[:, None, :].expand(n, 10, 10)
    image_then_text = (1-image['foreground_mse'].reshape(n, 10))[..., None] * (
        token[:, None, :] == label[:, None, None]).to(image0.dtype)
    return _join((root_quality, text_quality, ti_quality[:, None, :].expand(n, 10, 10),
                  image_quality, image_then_text))


def _summary(mass, quality, costs):
    q = (mass*quality).sum(-1)
    c = (mass*costs).sum(-1)
    return dict(utility=q-FEE*c, quality=q, macs=c,
                route_probability=torch.stack([part.sum(-1) for part in mass.split(WIDTHS, -1)], -1))


def complete(model, inputs, target, label):
    """Return live finite-law tensors and actual diagnostic-only forward work.

    Callers choose no_grad for reporting. Qualification may differentiate this
    function on its own model/graph, with full-support tie conditions checked.
    No categorical sample or model.tree/objective call is made here.
    """
    work = Work(model)
    try:
        return _complete(work, model, inputs, target, label)
    except BaseException as error:
        evidence = dict(diagnostic_work_calls=list(work.calls), diagnostic_work_attempts=list(work.attempts))
        if isinstance(error, PathFailure):
            error.evidence.update(evidence)
        else:
            error.complete_diagnostic_evidence = evidence
        raise


def _complete(work, model, inputs, target, label):
    shared = draft(model, inputs, work)
    n = len(inputs)
    h, tl, il, p0 = [shared[k] for k in ('h', 'text_logits', 'image_logits', 'text_p')]
    tokens = torch.arange(10, dtype=torch.int64).expand(n, 10)
    image0 = shared['image'][:, None, :].expand(n, 10, 64)
    ctx0 = context(_repeat(h, 10), tokens.reshape(-1), image0.reshape(-1, 64)).reshape(n, 10, 90)
    text_logits = _repeat(tl, 10)+work.mlp('text_refiner', ctx0.reshape(-1, 90))
    _, pt_flat = distribution(text_logits, torch.ones_like(text_logits, dtype=torch.bool), 'complete T')
    pt = pt_flat.reshape(n, 10, 10)
    image_i_logits = _repeat(il, 10)+work.mlp('image_refiner', ctx0.reshape(-1, 90))
    finite(image_i_logits, 'complete I logits')
    image_i = image_i_logits.sigmoid().reshape(n, 10, 64)
    ctx_i = context(_repeat(h, 10), tokens.reshape(-1), image_i.reshape(-1, 64)).reshape(n, 10, 90)
    it_logits = _repeat(tl, 10)+work.mlp('text_refiner', ctx_i.reshape(-1, 90))
    _, pit_flat = distribution(it_logits, torch.ones_like(it_logits, dtype=torch.bool), 'complete IT')
    pit = pit_flat.reshape(n, 10, 10)
    # ctx0 indexed by j is exactly the post-T context; T never changes image.
    image_ti_logits = _repeat(il, 10)+work.mlp('image_refiner', ctx0.reshape(-1, 90))
    finite(image_ti_logits, 'complete TI logits')
    image_ti = image_ti_logits.sigmoid().reshape(n, 10, 64)
    ctx_t = ctx0[:, None, :, :].expand(n, 10, 10, 90)
    token1 = tokens[:, None, :].expand(n, 10, 10)
    actions = (
        _actor(work, ctx0, p0[:, None, :].expand(n, 10, 10), tokens, (0, 0), BASE, 'complete root actor'),
        _actor(work, ctx_t, pt[:, :, None, :].expand(n, 10, 10, 10), token1,
               (1, 0), BASE+ACTOR+TEXT, 'complete T actor'),
        _actor(work, ctx_i, p0[:, None, :].expand(n, 10, 10), tokens,
               (0, 1), BASE+ACTOR+IMAGE, 'complete I actor'))
    greedy_actions = tuple(torch.nn.functional.one_hot(p.argmax(-1), 3).to(p.dtype) for p in actions)
    mass, greedy_mass = (_mass(p0, pt, pit, a) for a in (actions, greedy_actions))
    _valid_mass(mass, 'stochastic', True)
    _valid_mass(greedy_mass, 'greedy actor / stochastic tokens', False)
    a0, at, ai = actions
    actor_product = _join((a0[..., 0], a0[..., 1, None]*at[..., 0], a0[..., 1, None]*at[..., 2],
        a0[..., 2]*ai[..., 0], (a0[..., 2]*ai[..., 1])[..., None].expand(n, 10, 10)))
    finite(actor_product, 'complete actor product')
    require((actor_product > 0).all() and (actor_product <= 1).all(), 'Invalid actor probability product')
    matches = _mass(torch.ones_like(p0), torch.ones_like(pt), torch.ones_like(pit), greedy_actions) > 0
    require(torch.equal(greedy_mass > 0, matches), 'Greedy legal-history probability underflow', mass=greedy_mass)
    overlap = (mass*matches.to(mass.dtype)).sum(-1)
    overlap_g = (greedy_mass*actor_product).sum(-1)
    tv = 1-overlap
    tv_l1 = (mass-greedy_mass).abs().sum(-1)/2
    require(((overlap-overlap_g).abs() <= 2e-12).all() and ((tv-tv_l1).abs() <= 2e-12).all()
            and (overlap >= -2e-12).all() and (overlap <= 1+2e-12).all(),
            'Complete event/overlap/TV identity failed', h=overlap, h_greedy=overlap_g, tv=tv, tv_l1=tv_l1)
    quality = _leaf_quality(image0, image_i, image_ti, tokens, target, label)
    costs = torch.tensor(ROUTE_COSTS, dtype=torch.float64).repeat_interleave(torch.tensor(WIDTHS))
    finite(quality, 'complete leaf quality')
    require((quality >= 0).all() and (quality <= 1).all(), 'Complete terminal quality range')
    stochastic, greedy = (_summary(m, quality, costs) for m in (mass, greedy_mass))
    lower = stochastic['utility']+SPAN*overlap-SPAN
    finite(lower, 'complete greedy lower value')
    require((lower <= greedy['utility']+2e-10).all(), 'Complete greedy comparison bound failed')
    require(work.macs == n*COMPLETE_FORWARD_MACS, 'Complete diagnostic actual work mismatch')
    gaps = [p.detach().sort(-1).values for p in actions]
    greedy_gap = torch.stack([(p[..., -1]-p[..., -2]).reshape(n, -1).min(-1).values for p in gaps], -1).min(-1).values
    confidence_gap = torch.stack([p.detach().sort(-1).values.diff(dim=-1).reshape(n, -1).min(-1).values
                                  for p in (p0, pt, pit)], -1).min(-1).values
    calls = [dict(row, scope='complete_law_diagnostic_forward') for row in work.calls]
    attempts = [dict(row, scope='complete_law_diagnostic_forward') for row in work.attempts]
    return dict(stochastic=stochastic, greedy=greedy, h=overlap, h_greedy=overlap_g, tv=tv, tv_l1=tv_l1,
        lower=lower, mass=mass, greedy_mass=greedy_mass, leaf_quality=quality, leaf_utility=quality-FEE*costs,
        actor_probability_product=actor_product, agrees_with_greedy=matches, actor_probabilities=actions,
        minimum_greedy_gap=greedy_gap, minimum_confidence_gap=confidence_gap,
        actual_training_forward_macs=work.macs, actual_diagnostic_forward_macs=work.macs,
        work_calls=calls, work_attempts=attempts, work_scope='complete_law_diagnostic_forward',
        objective_is_confidence_bound=False, executed_categorical_draws=0)
