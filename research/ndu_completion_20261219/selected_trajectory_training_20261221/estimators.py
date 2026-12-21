"""Two separate streams, a shared deterministic graph, and explicit ascent surrogates."""
import torch
from path_math import BASE, PathFailure, Work, finite, require, score
from selected_paths import draft, rollout

ARMS = ('path_zero', 'path_loo', 'event_bound_loo')
SPAN = 1.04208


def streams(seed):
    require(seed in (1103, 2207, 3301), 'Unknown fixed seed')
    return tuple(torch.Generator(device='cpu').manual_seed(seed+offset)
                 for offset in (2100000, 12100000))


def sample_pair(model, inputs, generators):
    require(len(generators) == 2 and generators[0] is not generators[1]
            and all(isinstance(g, torch.Generator) and g.device.type == 'cpu' for g in generators),
            'Two distinct CPU Generator instances required')
    require(not torch.equal(generators[0].get_state(), generators[1].get_state()), 'Identical random-stream states')
    work, paths = Work(model), []
    try:
        shared = draft(model, inputs, work)
        for generator in generators:
            paths.append(rollout(model, shared, work, generator=generator))
        logical = sum(int(p['inference_macs'].sum()) for p in paths)
        require(work.macs == logical-len(inputs)*BASE, 'Shared-draft training work accounting')
        return dict(paths=paths, work=work, shared=shared, actual_training_forward_macs=work.macs,
                    logical_inference_macs=logical, shared_draft_saved_macs=len(inputs)*BASE)
    except BaseException as error:
        details = dict(work_calls=list(work.calls), work_attempts=list(work.attempts), completed_paths=paths)
        if isinstance(error, PathFailure):
            error.evidence.update(details)
        else:
            error.selected_path_evidence = details
        raise


def path_surrogate(path, value, baseline=0, event=False):
    """value stays live; only the score coefficient (including baseline) is stopped."""
    augmented = value + SPAN*path['agrees_with_greedy'].to(value.dtype) if event else value
    coefficient = (augmented-baseline).detach()
    return value + coefficient*path['pi_logp']


def objective(pair, target, label, arm):
    require(arm in ARMS and len(pair['paths']) == 2, 'Unknown arm or incomplete pair')
    scored = [score(p, target, label) for p in pair['paths']]
    values = [s['value'] for s in scored]
    event = arm == 'event_bound_loo'
    augmented = [v + SPAN*p['agrees_with_greedy'].to(v.dtype) if event else v
                 for v, p in zip(values, pair['paths'], strict=True)]
    contributions = [path_surrogate(p, values[i], 0 if arm == 'path_zero' else augmented[1-i], event)
                     for i, p in enumerate(pair['paths'])]
    direct = (values[0]+values[1])/2
    ascent = (contributions[0]+contributions[1])/2
    optimized_sample = (augmented[0]+augmented[1])/2-(SPAN if event else 0)
    finite(ascent, 'joint ascent surrogate')
    finite(optimized_sample, 'sampled optimized objective')
    return dict(loss=-ascent.mean(), ascent=ascent, direct=direct, score_term=ascent-direct,
                sampled_utility=direct, sampled_objective=optimized_sample, scored=scored,
                event=event, objective_is_confidence_bound=False)


def overlap_surrogate(path):
    """Qualification only: weight by detached greedy token mass on matching histories."""
    require(path['mode'] in ('forced', 'greedy'), 'Greedy-overlap qualification mode')
    weight = path['actor_probability_product']
    result = weight + weight.detach()*path['token_logp']
    return torch.where(path['agrees_with_greedy'], result, torch.zeros_like(result))
