"""Audit only saved qualification arrays; never import Torch or study modules."""
import json
import numpy as np


def require(ok, message):
    if not bool(ok):
        raise ValueError(message)


def close(actual, expected, atol, rtol=0):
    a, b = np.asarray(actual), np.asarray(expected)
    require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), 'Finite matching arrays')
    error = np.abs(a.astype(np.float64)-b.astype(np.float64))
    require(np.all(error <= atol+rtol*np.abs(b)), 'Saved numerical relation exceeds fixed tolerance')
    return float(error.max(initial=0))


def arrays(path):
    with np.load(path, allow_pickle=False) as source:
        output = {name: source[name].copy() for name in source.files}
    require(all(value.dtype.kind != 'O' for value in output.values()), 'No object arrays')
    return output


def unpack(root, stem):
    archive = arrays(root/(stem+'.npz'))
    seen = set()

    def resolve(item):
        if isinstance(item, dict) and set(item) == {'array', 'shape', 'dtype'}:
            key = item['array']; seen.add(key)
            value = archive[key]
            require(list(value.shape) == item['shape'] and value.dtype.str == item['dtype'], 'Typed saved array')
            return value
        if isinstance(item, dict):
            return {key: resolve(value) for key, value in item.items()}
        if isinstance(item, list):
            return [resolve(value) for value in item]
        return item

    value = resolve(json.loads((root/(stem+'.json')).read_bytes()))
    require(seen == set(archive), 'Exact snapshot array inventory')
    return value


def work_macs(calls, attempts):
    require(calls == attempts, 'Every recorded attempted Linear returned')
    for row in calls:
        require(row['macs'] == row['rows']*row['input_width']*row['output_width'], 'Linear dimensions/MAC')
        require(row['scope'] == 'actual_training_forward', 'Saved forward-work scope')
    return sum(row['macs'] for row in calls)


def path_checks(path, plan):
    n = len(path['token'])
    require(path['image'].shape == (n, 64) and np.isfinite(path['image']).all()
            and ((path['image'] >= 0) & (path['image'] <= 1)).all(), 'Image payload domain')
    require(path['token'].dtype == np.int64 and ((path['token'] >= 0) & (path['token'] < 10)).all(), 'Final token')
    used = np.zeros((n, 2), bool); done = np.zeros(n, bool)
    spent = np.full(n, 5792, np.int64); counts = np.zeros(n, np.int64)
    routes = np.zeros(n, np.int64); agrees = np.ones(n, bool)
    actor_logp = np.zeros(n); token_logp = np.zeros(n)
    draws, decisions = path['draws'], path['decisions']
    require(draws[0]['kind'] == 'draft', 'Draft draw first')
    token = draws[0]['index'].copy()
    actor_draws = [x for x in draws if x['kind'] == 'actor']
    text_draws = [x for x in draws if x['kind'] == 'T']
    require(len(actor_draws) == len(decisions), 'Actor draw/decision count')
    for event, drawn in zip(decisions, actor_draws, strict=True):
        ids = np.flatnonzero(~done & ~used.all(-1))
        require(np.array_equal(event['rows'], ids) and np.array_equal(drawn['rows'], ids), 'Only live rows decide')
        require(np.array_equal(event['used'], used[ids]) and np.array_equal(event['spent_before'], spent[ids]), 'State before decision')
        require(np.array_equal(event['token'], token[ids]), 'Public current token')
        legal = np.column_stack((np.ones(len(ids), bool), ~used[ids, 0], ~used[ids, 1]))
        require(np.array_equal(event['legal'], legal), 'Full funded legal menu')
        require(np.array_equal(event['action'], drawn['index']), 'Saved action/draw binding')
        p, lp = event['probabilities'], event['log_probabilities']
        require(np.array_equal(p, drawn['probabilities']) and np.array_equal(lp, drawn['log_probabilities']), 'Saved categorical binding')
        require(np.isfinite(p).all() and (p[legal] > 0).all() and (p[~legal] == 0).all(), 'Legal positive probability')
        require(np.isfinite(lp[legal]).all() and np.isneginf(lp[~legal]).all(), 'Masked log-probability')
        close(p.sum(-1), np.ones(len(ids)), plan['mass_atol'])
        greedy = p.argmax(-1)
        require(np.array_equal(event['greedy'], greedy), 'First probability argmax')
        require((event['confidence_gap'] > 0).all() and (event['greedy_gap'] > 0).all(), 'Recorded strict local gaps')
        feature = event['feature']
        close(feature[:, 90:92], used[ids].astype(float), 0)
        close(feature[:, 92], (18000-spent[ids])/18000, plan['feature_atol'])
        close(feature[:, 16:26], np.eye(10)[token[ids]], 0)
        close(feature[:, 26:90], event['image_before'], 0)
        action = event['action']; agrees[ids] &= action == greedy
        if path['mode'] == 'greedy':
            require(np.array_equal(action, greedy), 'Actual greedy control')
        spent[ids] += 288; counts[ids] += 1
        stop = ids[action == 0]
        close(path['image'][stop], event['image_before'][action == 0], 0)
        require(np.array_equal(path['token'][stop], token[stop]), 'STOP preserves token')
        done[stop] = True
        selected_t = ids[action == 1]
        if len(selected_t):
            require(bool(text_draws), 'Text call has saved draw')
            draw = text_draws.pop(0)
            require(np.array_equal(draw['rows'], selected_t), 'Text draw rows')
            token[selected_t] = draw['index']
            routes[selected_t] = np.where(used[selected_t, 1], 4, 1)
            used[selected_t, 0] = True; spent[selected_t] += 3200
        selected_i = ids[action == 2]
        routes[selected_i] = np.where(used[selected_i, 0], 2, 3)
        used[selected_i, 1] = True; spent[selected_i] += 4928
    require(not text_draws and (done | used.all(-1)).all(), 'Every saved path terminates')
    for key, actual in [('token', token), ('used', used), ('route', routes), ('actor_decisions', counts),
                        ('inference_macs', spent), ('agrees_with_greedy', agrees), ('forced_stop', used.all(-1))]:
        require(np.array_equal(path[key], actual), 'Saved terminal field '+key)
    require(np.array_equal(spent, np.array([6080,9568,14496,11296,14496])[routes]) and (spent <= 18000).all(), 'Route/MAC budget')
    require(path['actual_forward_macs_excluding_draft'] == int((spent-5792).sum()), 'Actual non-draft work')
    for draw in draws:
        rows, index, p, lp = (draw[k] for k in ('rows','index','probabilities','log_probabilities'))
        close(p.sum(-1), np.ones(len(rows)), plan['mass_atol'])
        selected = lp[np.arange(len(rows)), index]
        require(np.isfinite(selected).all(), 'Chosen finite log-probability')
        (actor_logp if draw['kind'] == 'actor' else token_logp)[rows] += selected
        expected_sampled = path['mode'] == 'sample' or (path['mode'] == 'greedy' and draw['kind'] != 'actor')
        require(draw['sampled'] == expected_sampled, 'Mode-specific sampling flags')
    for key, value in [('actor_logp', actor_logp), ('token_logp', token_logp), ('pi_logp', actor_logp+token_logp)]:
        close(path[key], value, 2e-13)
    close(path['pi_probability'], np.exp(actor_logp+token_logp), plan['mass_atol'])
    close(path['actor_probability_product'], np.exp(actor_logp), plan['mass_atol'])
    if path['mode'] == 'forced':
        require(path['generator_before'] is None and path['generator_after'] is None, 'Forced does not consume RNG')
    else:
        require(path['generator_before'].dtype == path['generator_after'].dtype == np.uint8, 'Saved RNG state dtype')
    return dict(paths=n, linear_macs=int(spent.sum()), actor_decisions=int(counts.sum()),
                routes=np.bincount(routes, minlength=5).tolist())


def gradient_checks(root, seed, journal, plan):
    values, directions = arrays(root/f'gradients_{seed}.npz'), arrays(root/f'directions_{seed}.npz')
    names = sorted(name.removeprefix('old_utility/') for name in values if name.startswith('old_utility/'))
    require(len(names) == 18 and set(names) == set(directions), '18 saved parameter directions')
    max_error, comparisons = 0., 0
    mapping = [('canonical_'+x, 'old_'+x) for x in ('utility','lower','h')]
    mapping += [('zero','old_utility'),('loo_expectation','old_utility'),('event_loo_expectation','old_lower'),
                ('h_event','old_h'),('h_greedy_mixed','old_h')]
    for name in names:
        for actual, expected in mapping:
            max_error = max(max_error, close(values[actual+'/'+name], values[expected+'/'+name],
                                            plan['gradient_atol'], plan['gradient_rtol']))
            comparisons += 1
        combined = sum(values[prefix+'/'+name] for prefix in ('direct','token_score','actor_score'))
        max_error = max(max_error, close(combined, values['old_utility/'+name], plan['gradient_atol'], plan['gradient_rtol']))
        comparisons += 1
        direction = directions[name]
        close(np.abs(direction), np.full(direction.shape, 1/np.sqrt(direction.size)), 2*np.finfo(float).eps)
        close(np.array(np.square(direction).sum()), np.array(1.), 2e-14)
    p, g, event, weight = (values[k] for k in ('probability','greedy_mass','agrees','actor_product'))
    require(p.shape == g.shape == event.shape == weight.shape == (2,320) and (p > 0).all(), 'Saved law layout/support')
    close(p.sum(-1), np.ones(2), plan['mass_atol']);close(g.sum(-1), np.ones(2), plan['mass_atol'])
    close(g*weight, p*event, plan['mass_atol'])
    observed = [row for row in journal if row['kind'] == 'finite_difference_values' and row['seed'] == seed]
    require(len(observed) == 1 and len(observed[0]['values']) == observed[0]['comparisons'] == 72, '72 saved finite differences')
    keys=set();maximum_fd_error=0.
    for row in observed[0]['values']:
        name, step, objective = (row[k] for k in ('parameter','step','objective'))
        key=(name,step,objective);require(key not in keys,'Unique difference');keys.add(key)
        require(name in names and step in plan['difference_steps'] and objective in ('utility','lower'), 'Fixed difference grid')
        require(row['difference'] == (row['plus']-row['minus'])/(2*step), 'Saved central difference arithmetic')
        products=values['old_'+objective+'/'+name]*directions[name]
        bound=64*np.finfo(float).eps*np.abs(products).sum()+1e-15
        close(np.array(row['analytic']),np.array(products.sum()),float(bound))
        maximum_fd_error=max(maximum_fd_error,close(np.array(row['difference']),np.array(row['analytic']),
                                                  plan['difference_atol'],plan['difference_rtol']))
        require(row['only_endpoint_order_was_checked'] is True,'Finite-difference scope')
    return dict(gradient_tensor_comparisons=comparisons,maximum_gradient_error=max_error,
                finite_differences=72,maximum_finite_difference_error=maximum_fd_error)
