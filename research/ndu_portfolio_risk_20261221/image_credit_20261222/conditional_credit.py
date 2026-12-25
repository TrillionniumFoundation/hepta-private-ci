"""Selected paths plus correct-token continuation; original quality and fees stay intact."""
import math
import time
import torch
from coupled_uniforms import uniform_table
from path_math import (ACTOR, BASE, FEE, IMAGE, TEXT, Work, context, distribution,
                       features, finite, legal_actions, require, score)
from proposal_masses import PROFILES, weights
from selected_paths import draft, rollout


def draw_batch(model, inputs, samples, generator, scheme):
    """All target-blind paths finish before credit_losses receives any targets."""
    require(type(samples) is int and samples > 0, 'Positive sample count')
    require(scheme in ('multinomial', 'iid_grid', 'lhs_grid'), 'Sampling scheme')
    require(isinstance(generator, torch.Generator) and generator.device.type == 'cpu', 'CPU random stream')
    rng_before = generator.get_state().clone()
    start = time.perf_counter_ns()
    table = None if scheme == 'multinomial' else uniform_table(len(inputs), samples, generator, scheme)
    sampling_ns = time.perf_counter_ns()-start
    work = Work(model)
    shared = draft(model, inputs, work)
    paths, choice_times = [], []
    for lane in range(samples):
        kwargs = dict(generator=generator) if table is None else dict(uniforms=table['uniforms'][:, lane, :])
        paths.append(rollout(model, shared, work, choice_times=choice_times, **kwargs))
    return dict(shared=shared, work=work, paths=paths, scheme=scheme, table=table,
                sampled_forward_macs=work.macs, sampled_call_count=len(work.calls),
                generator_before=rng_before, generator_after=generator.get_state().clone(),
                sampling_ns=sampling_ns, choice_times=choice_times, consumed=False)


def psi(reward, critic, risk_aversion):
    require(type(risk_aversion) in (int, float) and math.isfinite(risk_aversion)
            and risk_aversion >= 0, 'Finite nonnegative risk parameter')
    delta = reward-critic
    answer = delta if risk_aversion == 0 else -(-risk_aversion*delta).expm1()/risk_aversion
    finite(answer, 'OCE coefficient')
    return answer


def correct_suffix(model, shared, work, path, target, label, profile):
    """Only the two post-T terminal branches; no mean-budget continuation or label sampling."""
    require(profile in PROFILES and shared['owner'] is model and shared['work'] is work,
            'Counterfactual ownership/profile')
    root = path['decisions'][0]
    rows = root['rows'][root['action'] == 1]
    if not len(rows):
        return None
    require(len(path['decisions']) == 2, 'T prefix requires its funded second actor')
    text = next(item for item in path['draws'] if item['kind'] == 'T')
    require(torch.equal(text['rows'], rows), 'Root-T draw row identity')
    second = path['decisions'][1]
    positions = torch.searchsorted(second['rows'], rows)
    require((positions < len(second['rows'])).all(), 'Missing post-T rows')
    require(torch.equal(second['rows'][positions], rows), 'Post-T row identity')
    used, spent = second['used'][positions], second['spent_before'][positions]
    require(used[:, 0].all() and not used[:, 1].any()
            and (spent == BASE+ACTOR+TEXT).all()
            and torch.equal(second['image_before'][positions], shared['image'][rows]),
            'Post-T physical-state contract', used=used, spent=spent)
    correct = label[rows]
    ctx = context(shared['h'][rows], correct, shared['image'][rows])
    feature = features(ctx, text['probabilities'], correct, used, spent)
    before = work.macs
    actor_logp, actor_p = distribution(work.actor(feature), legal_actions(used, spent), 'correct-token actor')
    image_logits = shared['image_logits'][rows]+work.mlp('image_refiner', ctx)
    finite(image_logits, 'correct-token refined image logits')
    image = image_logits.sigmoid()
    costs = torch.stack((spent+ACTOR, spent+ACTOR+IMAGE), -1)
    require((costs[:, 0] == 9568).all() and (costs[:, 1] == 14496).all(), 'Counterfactual complete fees')
    returns = torch.stack([score(dict(token=correct, image=picture, inference_macs=costs[:, a]),
                                 target[rows], correct)['value']
                           for a, picture in enumerate((shared['image'][rows], image))], -1)
    text_weights = weights(text['probabilities'], profile)
    actor_weights = weights(actor_p, profile)
    token_weight = text_weights['mass'].gather(-1, correct[:, None])
    branch_weight = token_weight*actor_weights['mass'][:, (0, 2)]
    initial = path['draws'][0]
    prefix_logp = initial['log_probabilities'].gather(-1, initial['index'][:, None]).squeeze(-1)[rows]
    prefix_logp = prefix_logp+root['log_probabilities'][rows, 1]
    suffix_logp = text['log_probabilities'].gather(-1, correct[:, None])+actor_logp[:, (0, 2)]
    finite(prefix_logp, 'T prefix logp')
    finite(suffix_logp, 'correct-token suffix logp')
    require(work.macs-before == len(rows)*(ACTOR+IMAGE), 'Counterfactual actual-work count')
    return dict(rows=rows, weight=branch_weight.detach(), reward=returns, costs=costs,
                prefix_logp=prefix_logp, suffix_logp=suffix_logp, image=image,
                feature=feature, text_mass=text_weights, actor_mass=actor_weights,
                actual_forward_macs=work.macs-before, profile=profile)


def credit_losses(model, batch, target, label, critic, profile, risk_aversion=5.0):
    """Model and independent-critic partial gradients; no LOO between correlated lanes.

    ideal_p is exact only with the ideal categorical prefix/base law. Under midpoint
    sampling, midpoint_q_integrand preserves the mean of the old implemented estimator;
    it does not differentiate q or remove that estimator's ideal-P discretization bias.
    """
    require(profile in PROFILES and not batch['consumed'], 'Profile or repeated batch consumption')
    batch['consumed'] = True
    shared, work, paths = batch['shared'], batch['work'], batch['paths']
    require(shared['owner'] is model and work.model is model and len(paths) > 0
            and work.macs == batch['sampled_forward_macs']
            and len(work.calls) == batch['sampled_call_count'], 'Sampled-work ownership')
    finite(critic, 'independent critic values')
    require(critic.shape == (len(shared['h']),), 'Critic layout')
    before = work.macs
    model_terms, critic_terms, records = [], [], []
    for path in paths:
        observed = score(path, target, label)
        is_t = path['decisions'][0]['action'] == 1
        base_reward = torch.where(is_t, -FEE*path['inference_macs'].to(torch.float64), observed['value'])
        coefficient = psi(base_reward, critic.detach(), risk_aversion)
        model_term = coefficient+coefficient.detach()*path['pi_logp']
        critic_term = critic+psi(base_reward.detach(), critic, risk_aversion)
        suffix = correct_suffix(model, shared, work, path, target, label, profile)
        if suffix is not None:
            rows = suffix['rows']
            negative_cost = -FEE*suffix['costs'].to(torch.float64)
            delta = (psi(suffix['reward'], critic.detach()[rows, None], risk_aversion)
                     -psi(negative_cost, critic.detach()[rows, None], risk_aversion))
            logp = suffix['prefix_logp'][:, None]+suffix['suffix_logp']
            model_add = (suffix['weight']*(delta+delta.detach()*logp)).sum(-1)
            critic_delta = (psi(suffix['reward'].detach(), critic[rows, None], risk_aversion)
                            -psi(negative_cost, critic[rows, None], risk_aversion))
            critic_add = (suffix['weight']*critic_delta).sum(-1)
            model_term = model_term.index_add(0, rows, model_add)
            critic_term = critic_term.index_add(0, rows, critic_add)
        finite(model_term, 'model surrogate')
        finite(critic_term, 'critic surrogate')
        model_terms.append(model_term)
        critic_terms.append(critic_term)
        records.append(dict(path=path, observed=observed, base_reward=base_reward,
                            suffix=suffix, is_t=is_t))
    extra = work.macs-before
    prefixes = sum(int(row['is_t'].sum()) for row in records)
    require(extra == prefixes*(ACTOR+IMAGE), 'Credit aggregate work inventory')
    model_surrogate, critic_surrogate = torch.stack(model_terms, -1), torch.stack(critic_terms, -1)
    return dict(model_loss=-model_surrogate.mean(), critic_loss=-critic_surrogate.mean(),
                model_surrogate=model_surrogate, critic_surrogate=critic_surrogate,
                records=records, profile=profile, risk_aversion=risk_aversion,
                sampled_forward_macs=batch['sampled_forward_macs'],
                credit_forward_macs=extra, t_prefixes=prefixes, forward_macs=work.macs,
                calls=work.calls, attempts=work.attempts, full_tree_calls=0,
                backward_macs=None)
