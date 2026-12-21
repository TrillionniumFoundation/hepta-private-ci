"""Independent old-tree versus selected-path value, state, ledger and RNG checks."""
import json
import os
import numpy as np
import torch
from experiment_io import PLAN, batch, initial, npz, state_identity
from path_math import Work, require, score
from selected_paths import draft, forced_menu, rollout


def array(value):
    return value.detach().cpu().numpy().copy() if isinstance(value, torch.Tensor) else np.asarray(value)


class Checks:
    def __init__(self, stream, output):
        self.stream, self.output, self.count = stream, output, 0

    def record(self, value):
        self.stream.write(json.dumps(value, sort_keys=True, allow_nan=False)+'\n')
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def numeric(self, name, actual, expected, atol=0, rtol=0):
        a, b = array(actual), array(expected)
        finite = bool(np.isfinite(a).all() and np.isfinite(b).all())
        shape = a.shape == b.shape
        error = np.abs(a.astype(np.float64)-b.astype(np.float64)) if shape and finite else None
        passed = bool(error is not None and np.all(error <= atol+rtol*np.abs(b)))
        self.count += 1
        self.record(dict(kind='numeric', name=name, passed=passed, atol=atol, rtol=rtol,
            actual_shape=list(a.shape), expected_shape=list(b.shape), finite=finite,
            maximum_error=float(error.max(initial=0)) if error is not None else None))
        if not passed:
            npz(self.output/f'FAILED_CHECK_{self.count:04d}.npz', dict(actual=a, expected=b))
        require(passed, 'Numerical qualification failed: '+name)

    def condition(self, name, passed, **details):
        self.count += 1
        self.record(dict(kind='condition', name=name, passed=bool(passed), **details))
        require(passed, 'Qualification condition: '+name)


def reference_bundle(model, x, target, label):
    tree = model.tree(x)
    actions = model.action_probabilities(tree)
    mass = model.terminal_mass(tree, actions)
    greedy = model.terminal_mass(tree, model.action_probabilities(tree, greedy=True))
    rewards = model.flat_rewards(tree, target, label)
    values = rewards-model.costs[None, :]*PLAN['fee']
    support = greedy.detach() > 0
    h = (mass*support).sum(-1)
    return dict(tree=tree, actions=actions, mass=mass, greedy=greedy, rewards=rewards, values=values,
                support=support, h=h, utility=(mass*values).sum(-1),
                lower=(mass*values).sum(-1)-PLAN['span']*(1-h), greedy_utility=(greedy*values).sum(-1))


def reference_guards(ref, checks, prefix):
    tree = ref['tree']
    for name in ('p0', 'pt', 'pit'):
        p = tree[name]
        checks.condition(prefix+'/'+name+'/positive', torch.isfinite(p).all() and (p > 0).all())
    for name in ('p0', 'pt'):
        gap = tree[name].detach().sort(-1).values.diff(dim=-1).min()
        checks.condition(prefix+'/'+name+'/strict_order', gap > 0, minimum_gap=float(gap))
    for name, p, legal in zip(('a0', 'at', 'ai'), ref['actions'], ([1, 1, 1], [1, 0, 1], [1, 1, 0]), strict=True):
        mask = torch.tensor(legal, dtype=torch.bool)
        gap = p.detach().sort(-1).values[..., -1]-p.detach().sort(-1).values[..., -2]
        checks.condition(prefix+'/'+name+'/positive', torch.isfinite(p).all()
            and (p[..., mask] > 0).all() and (p[..., ~mask] == 0).all())
        checks.condition(prefix+'/'+name+'/strict_greedy', (gap > 0).all(), minimum_gap=float(gap.min()))


def prepare_seed(args, data, seed, cls, checks):
    selected, reference = initial(args.inputs, seed, cls), initial(args.inputs, seed, cls)
    before, ref_before = state_identity(selected), state_identity(reference)
    checks.condition(f'{seed}/independent_parameters', before == ref_before and all(
        p is not q and p.data_ptr() != q.data_ptr()
        for p, q in zip(selected.parameters(), reference.parameters(), strict=True)))
    x, target, label = batch(data, PLAN['qualification_rows'])
    require(not x.requires_grad and not target.requires_grad, 'Constant qualification observations')
    ref = reference_bundle(reference, x, target, label)
    reference_guards(ref, checks, str(seed))
    forced, metadata = forced_menu(len(x))
    work = Work(selected)
    shared = draft(selected, x.repeat_interleave(320, 0), work)
    path = rollout(selected, shared, work, forced=forced, mode='forced')
    scored = score(path, target.repeat_interleave(320, 0), label.repeat_interleave(320, 0))
    return dict(model=selected, reference=reference, before=before, reference_before=ref_before,
        x=x, target=target, label=label, ref=ref, forced=forced, metadata=metadata,
        work=work, shared=shared, path=path, scored=scored, seed=seed)


def compare_path(bundle, path, rows, checks, name):
    tree, ref = bundle['ref']['tree'], bundle['ref']
    initial_token, final_token, route = path['draws'][0]['index'], path['token'], path['route']
    offset = torch.tensor([0, 10, 110, 210, 220], dtype=torch.int64)[route]
    leaf = torch.where((route == 0) | (route == 3), offset+initial_token,
                       offset+10*initial_token+final_token)
    t = len(bundle['x'])
    images = torch.cat((tree['image0'], tree['image0'][:, :, None, :].expand(t, 10, 10, 64).reshape(t, 100, 64),
        tree['image_ti'].reshape(t, 100, 64), tree['image_i'],
        tree['image_i'][:, :, None, :].expand(t, 10, 10, 64).reshape(t, 100, 64)), 1)
    checks.numeric(name+'/image', path['image'], images[rows, leaf], PLAN['feature_atol'])
    checks.numeric(name+'/pi_probability', path['pi_probability'], ref['mass'][rows, leaf], PLAN['probability_atol'])
    checks.numeric(name+'/greedy_support', path['agrees_with_greedy'], ref['support'][rows, leaf])
    checks.numeric(name+'/cost', path['inference_macs'], bundle['reference'].costs[leaf])
    value = score(path, bundle['target'][rows], bundle['label'][rows])
    checks.numeric(name+'/reward', value['quality'], ref['rewards'][rows, leaf], PLAN['reward_atol'])
    checks.numeric(name+'/value', value['value'], ref['values'][rows, leaf], PLAN['objective_atol'])
    for number, event in enumerate(path['decisions']):
        ids, used = event['rows'], event['used']
        r, i, k = rows[ids], initial_token[ids], event['token']
        expected_x, expected_p = tree['x0'][r, i], ref['actions'][0][r, i]
        after_t, after_i = used[:, 0], used[:, 1]
        expected_x = torch.where(after_t[:, None], tree['xt'][r, i, k], expected_x)
        expected_p = torch.where(after_t[:, None], ref['actions'][1][r, i, k], expected_p)
        expected_x = torch.where(after_i[:, None], tree['xi'][r, i], expected_x)
        expected_p = torch.where(after_i[:, None], ref['actions'][2][r, i], expected_p)
        checks.numeric(f'{name}/decision{number}/feature', event['feature'], expected_x, PLAN['feature_atol'])
        checks.numeric(f'{name}/decision{number}/p', event['probabilities'], expected_p, PLAN['probability_atol'])
        checks.numeric(f'{name}/decision{number}/greedy', event['greedy'], expected_p.argmax(-1))
        checks.condition(f'{name}/decision{number}/smooth',
            (event['confidence_gap'] > 0).all() and (event['greedy_gap'] > 0).all(),
            minimum_confidence_gap=float(event['confidence_gap'].min()), minimum_greedy_gap=float(event['greedy_gap'].min()))
    for number, draw in enumerate(path['draws']):
        p, lp, ids = draw['probabilities'], draw['log_probabilities'], draw['rows']
        checks.numeric(f'{name}/draw{number}/mass', p.sum(-1), torch.ones(len(p)), PLAN['mass_atol'])
        checks.numeric(f'{name}/draw{number}/weight_renormalization', p/p.sum(-1, keepdim=True), p, PLAN['mass_atol'])
        checks.numeric(f'{name}/draw{number}/normalized_logit_softmax', lp.softmax(-1), p, PLAN['mass_atol'])
        if draw['kind'] == 'actor':
            continue
        r, i = rows[ids], initial_token[ids]
        expected = tree['p0'][r] if draw['kind'] == 'draft' else torch.where(
            (route[ids] == 4)[:, None], tree['pit'][r, i], tree['pt'][r, i])
        checks.numeric(f'{name}/draw{number}/text_p', p, expected, PLAN['probability_atol'])
        selected = draw['index'][:, None]
        checks.numeric(f'{name}/draw{number}/selected_logp', lp.gather(-1, selected),
                       expected.gather(-1, selected).log(), PLAN['logprob_atol'])
    return leaf


def replay_sampler(path, checks, name):
    require(path['mode'] in ('sample', 'greedy'), 'Replay needs an actual random-stream path')
    replay = torch.Generator(device='cpu')
    replay.set_state(path['generator_before'])
    draws = 0
    for number, item in enumerate(path['draws']):
        if item['sampled']:
            sampled = torch.multinomial(item['probabilities'].detach(), 1, replacement=True, generator=replay).squeeze(-1)
            checks.numeric(f'{name}/draw{number}/same_library_replay', sampled, item['index'])
            draws += len(sampled)
        else:
            checks.numeric(f'{name}/draw{number}/greedy_actor', item['index'], item['probabilities'].argmax(-1))
    checks.condition(name+'/final_rng', torch.equal(replay.get_state(), path['generator_after']))
    return dict(mode=path['mode'], categorical_draws=draws, library='fixed Torch multinomial',
                independent_rng_algorithm_reimplementation=False)
