"""Shared full-law candidate. No data or execution at import.
Before use, verify the immutable 48d0160 helper source freeze.
All 320 histories and 100 post-T actor states remain live.
"""
import torch
from path_math import (ACTOR, BASE, FEE, IMAGE, ROUTE_COSTS, TEXT, PathFailure,
                       Work, context, distribution, finite, require)
from selected_paths import draft
from complete_diagnostics import (_actor, _join, _leaf_quality, _mass, _repeat,
                                  _summary, _valid_mass, SPAN, WIDTHS)

SHARED_FORWARD_MACS = 153632


def shared_complete(model, inputs, target, label):
    """Return live finite-law tensors and actual shared forward work.

    Callers choose no_grad for reporting. Qualification may differentiate this
    function on its own model/graph, with full-support tie conditions checked.
    No categorical sample or model.tree/objective call is made here.
    """
    work = Work(model)
    try:
        return _shared(work, model, inputs, target, label)
    except BaseException as error:
        evidence = dict(shared_work_calls=list(work.calls), shared_work_attempts=list(work.attempts))
        if isinstance(error, PathFailure):
            error.evidence.update(evidence)
        else:
            error.shared_complete_evidence = evidence
        raise


def _shared(work, model, inputs, target, label):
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
    # Reuse the live I table; every downstream adjoint accumulates.
    image_ti = image_i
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
    require(work.macs == n*SHARED_FORWARD_MACS, 'Shared complete actual work mismatch')
    gaps = [p.detach().sort(-1).values for p in actions]
    greedy_gap = torch.stack([(p[..., -1]-p[..., -2]).reshape(n, -1).min(-1).values for p in gaps], -1).min(-1).values
    confidence_gap = torch.stack([p.detach().sort(-1).values.diff(dim=-1).reshape(n, -1).min(-1).values
                                  for p in (p0, pt, pit)], -1).min(-1).values
    calls = [dict(row, scope='shared_complete_forward') for row in work.calls]
    attempts = [dict(row, scope='shared_complete_forward') for row in work.attempts]
    return dict(stochastic=stochastic, greedy=greedy, h=overlap, h_greedy=overlap_g, tv=tv, tv_l1=tv_l1,
        lower=lower, mass=mass, greedy_mass=greedy_mass, leaf_quality=quality, leaf_utility=quality-FEE*costs,
        actor_probability_product=actor_product, agrees_with_greedy=matches, actor_probabilities=actions,
        token_probabilities=(p0, pt, pit), image_tables=(image0, image_i, image_ti), leaf_costs=costs,
        minimum_greedy_gap=greedy_gap, minimum_confidence_gap=confidence_gap,
        actual_training_forward_macs=work.macs, actual_forward_macs=work.macs,
        work_calls=calls, work_attempts=attempts, work_scope='shared_complete_forward',
        objective_is_confidence_bound=False, executed_categorical_draws=0, shared_image_table=True)

