"""Target-blind selected-only forward with a separately forced-history interface."""
import time
import torch
from coupled_uniforms import COORDINATES, quantile_choose
from path_math import (ACTOR, BASE, BUDGET, IMAGE, ROUTE_COSTS, TEXT,
                       choose, context, distribution, features, finite, legal_actions, require)


def draft(model, inputs, work):
    finite(inputs, 'public input')
    require(work.model is model and inputs.ndim == 2 and inputs.shape[1] == 128 and len(inputs) > 0
            and ((inputs >= 0) & (inputs <= 1)).all()
            and ((inputs[:, 64:] == 0) | (inputs[:, 64:] == 1)).all(), 'Invalid public input')
    before = work.macs
    h = work.mlp('encoder', inputs).tanh()
    tl, il = work.linear('text_head', h), work.linear('image_head', h)
    lp, p = distribution(tl, torch.ones_like(tl, dtype=torch.bool), 'draft text')
    require(work.macs-before == len(inputs)*BASE, 'Draft executed-work mismatch')
    return dict(owner=model, work=work, h=h, text_logits=tl, image_logits=il,
                image=il.sigmoid(), text_logp=lp, text_p=p, actual_forward_macs=work.macs-before)


def validate_forced(forced, n):
    require(set(forced) == {'initial', 'actions', 'text'}, 'Forced-history fields')
    for name, shape in (('initial', (n,)), ('actions', (n, 2)), ('text', (n,))):
        x = forced[name]
        require(x.dtype == torch.int64 and x.device.type == 'cpu' and x.shape == shape, 'Forced layout: '+name)
    require(((forced['initial'] >= 0) & (forced['initial'] < 10)).all()
            and ((forced['actions'] >= -1) & (forced['actions'] < 3)).all()
            and ((forced['text'] >= -1) & (forced['text'] < 10)).all(), 'Forced index domain')


def forced_menu(input_count=1):
    """Qualification histories in the old 10/100/100/10/100 column order."""
    require(type(input_count) is int and input_count > 0, 'Positive forced input count')
    rows = [(i, 0, -1, -1, 0) for i in range(10)]
    for first, second, route in ((1, 0, 1), (1, 2, 2)):
        rows += [(i, first, second, j, route) for i in range(10) for j in range(10)]
    rows += [(i, 2, 0, -1, 3) for i in range(10)]
    rows += [(i, 2, 1, j, 4) for i in range(10) for j in range(10)]
    require(len(rows) == 320, 'Finite route inventory')
    packed = torch.tensor(rows, dtype=torch.int64).repeat(input_count, 1)
    forced = dict(initial=packed[:, 0], actions=packed[:, 1:3], text=packed[:, 3])
    metadata = dict(route=packed[:, 4], leaf=torch.arange(320).repeat(input_count),
                    input_row=torch.arange(input_count).repeat_interleave(320))
    return forced, metadata


def rollout(model, shared, work, generator=None, forced=None, mode='sample', uniforms=None, choice_times=None):
    """No targets. Float tensors update functionally; shared draft is never mutated."""
    require(shared['owner'] is model and shared['work'] is work and work.model is model, 'Draft/model ownership')
    require(mode in ('sample', 'greedy', 'forced') and (forced is not None) == (mode == 'forced'), 'Path mode')
    n, start_macs = len(shared['h']), work.macs
    if uniforms is not None:
        finite(uniforms, 'semantic uniforms')
        require(mode == 'sample' and forced is None and generator is None
                and uniforms.shape == (n, 4) and not uniforms.requires_grad
                and ((uniforms >= 0) & (uniforms < 1)).all(), 'Uniform mode contract', uniforms=uniforms)
    elif forced is not None:
        validate_forced(forced, n)
        require(generator is None, 'Forced path must not consume a random stream')
    else:
        require(isinstance(generator, torch.Generator) and generator.device.type == 'cpu', 'CPU random stream required')
    require(choice_times is None or isinstance(choice_times, list), 'Choice timing sink must be a list')
    def pick(lp, p, rows, coordinate, forced_index=None):
        start = None if choice_times is None else time.perf_counter_ns()
        answer = (choose(lp, p, generator, forced_index) if uniforms is None else
                  quantile_choose(lp, p, uniforms[rows, coordinate]))
        if choice_times is not None:
            choice_times.append(dict(coordinate=coordinate, rows=len(p), elapsed_ns=time.perf_counter_ns()-start,
                                     source='quantile' if uniforms is not None else
                                     'forced' if forced_index is not None else 'multinomial'))
        return answer
    rng_before = None if generator is None else generator.get_state().clone()
    tl, il, image, text_p = [shared[k] for k in ('text_logits', 'image_logits', 'image', 'text_p')]
    all_ids = torch.arange(n, dtype=torch.int64)
    token, token_logp = pick(shared['text_logp'], text_p, all_ids, 0, None if forced is None else forced['initial'])
    actor_logp = token_logp.new_zeros(n)
    used = torch.zeros((n, 2), dtype=torch.bool)
    spent = torch.full((n,), BASE, dtype=torch.int64)
    done, agrees = torch.zeros(n, dtype=torch.bool), torch.ones(n, dtype=torch.bool)
    counts, routes = torch.zeros(n, dtype=torch.int64), torch.zeros(n, dtype=torch.int64)
    draws = [dict(kind='draft', rows=all_ids, probabilities=text_p, log_probabilities=shared['text_logp'],
                  index=token, sampled=forced is None)]
    decisions, stop_images = [], []
    for step in range(2):
        ids = torch.nonzero(~done & ~used.all(-1), as_tuple=False).squeeze(-1)
        if len(ids) == 0:
            break
        ctx = context(shared['h'][ids], token[ids], image[ids])
        legal = legal_actions(used[ids], spent[ids])
        feature = features(ctx, text_p[ids], token[ids], used[ids], spent[ids])
        lp, p = distribution(work.actor(feature), legal, 'actor')
        greedy = p.argmax(-1)
        forced_action = (forced['actions'][ids, step] if forced is not None else greedy if mode == 'greedy' else None)
        action, selected_logp = pick(lp, p, ids, 1 if step == 0 else 3, forced_action)
        actor_logp = actor_logp.index_add(0, ids, selected_logp)
        agrees[ids] &= action == greedy
        decisions.append(dict(rows=ids, step=step, token=token[ids], feature=feature,
            probabilities=p, log_probabilities=lp, action=action, greedy=greedy, legal=legal,
            used=used[ids].clone(), spent_before=spent[ids].clone(), image_before=image[ids],
            confidence_gap=text_p[ids].detach().sort(-1).values.diff(dim=-1).min(-1).values,
            greedy_gap=p.detach().sort(-1).values[:, -1]-p.detach().sort(-1).values[:, -2]))
        draws.append(dict(kind='actor', rows=ids, probabilities=p, log_probabilities=lp,
                          index=action, sampled=mode == 'sample'))
        spent[ids] += ACTOR
        counts[ids] += 1
        stops = ids[action == 0]
        if len(stops):
            stop_images.append((stops, image[stops], token[stops]))
            done[stops] = True
        text_rows = ids[action == 1]
        if len(text_rows):
            updated = tl[text_rows] + work.mlp('text_refiner', ctx[action == 1])
            next_lp, next_p = distribution(updated, torch.ones_like(updated, dtype=torch.bool), 'refined text')
            next_token, selected = pick(next_lp, next_p, text_rows, 2,
                                        None if forced is None else forced['text'][text_rows])
            tl = tl.index_copy(0, text_rows, updated)
            text_p = text_p.index_copy(0, text_rows, next_p)
            token = token.index_copy(0, text_rows, next_token)
            token_logp = token_logp.index_add(0, text_rows, selected)
            draws.append(dict(kind='T', rows=text_rows, probabilities=next_p,
                              log_probabilities=next_lp, index=next_token, sampled=forced is None))
            routes[text_rows] = torch.where(used[text_rows, 1], 4, 1)
            used[text_rows, 0] = True
            spent[text_rows] += TEXT
        image_rows = ids[action == 2]
        if len(image_rows):
            updated = il[image_rows] + work.mlp('image_refiner', ctx[action == 2])
            finite(updated, 'refined image logits')
            il = il.index_copy(0, image_rows, updated)
            image = image.index_copy(0, image_rows, updated.sigmoid())
            routes[image_rows] = torch.where(used[image_rows, 0], 2, 3)
            used[image_rows, 1] = True
            spent[image_rows] += IMAGE
    require((done | used.all(-1)).all(), 'Unterminated selected path')
    if forced is not None:
        require(torch.equal(forced['text'] >= 0, used[:, 0])
                and (forced['actions'][counts == 1, 1] == -1).all(), 'Unused forced-history fields')
    expected = torch.tensor(ROUTE_COSTS, dtype=torch.int64)[routes]
    require(torch.equal(spent, expected) and (spent <= BUDGET).all()
            and torch.equal(spent, BASE+TEXT*used[:, 0]+IMAGE*used[:, 1]+ACTOR*counts), 'Inference ledger mismatch')
    actual = work.macs-start_macs
    require(actual == int((spent-BASE).sum()), 'Selected actual forward differs from non-draft path work')
    for ids, kept_image, kept_token in stop_images:
        require(torch.equal(image[ids], kept_image) and torch.equal(token[ids], kept_token), 'STOP changed payload')
    pi_logp = token_logp+actor_logp
    finite(pi_logp, 'complete pi log-probability')
    probability, overlap = pi_logp.exp(), actor_logp.exp()
    require(torch.isfinite(probability).all() and torch.isfinite(overlap).all()
            and (probability > 0).all() and (probability <= 1).all()
            and (overlap > 0).all() and (overlap <= 1).all(), 'Complete-path probability invalid or underflow',
            pi_logp=pi_logp, actor_logp=actor_logp, probability=probability, overlap=overlap)
    finite(image, 'terminal image')
    result = dict(token=token, image=image, used=used, route=routes, actor_decisions=counts,
        inference_macs=spent, actual_forward_macs_excluding_draft=actual, decisions=decisions, draws=draws,
        pi_logp=pi_logp, token_logp=token_logp, actor_logp=actor_logp, pi_probability=probability,
        actor_probability_product=overlap, agrees_with_greedy=agrees, forced_stop=used.all(-1), mode=mode,
        generator_before=rng_before, generator_after=None if generator is None else generator.get_state().clone())
    if uniforms is not None:
        result.update(uniforms=uniforms.detach().clone(), uniform_coordinates=COORDINATES,
                      sampling_source='midpoint_quantile')
    return result
