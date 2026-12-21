"""Independent dense-law construction and fixed three-graph value comparisons."""
import math
import torch
from experiment_io import batch, initial, state_identity
from path_math import require
from qualification_paths import reference_guards
from shared_identity import PLAN

WIDTHS = (10, 100, 100, 10, 100)


def summary(mass, quality, cost):
    return dict(utility=(mass*(quality-PLAN['fee']*cost)).sum(-1), quality=(mass*quality).sum(-1),
        macs=(mass*cost).sum(-1), route_probability=torch.stack([p.sum(-1) for p in mass.split(WIDTHS, -1)], -1))


def dense_reference(model, x, target, label):
    calls, attempts = [], []
    had, previous, bound = 'linear' in model.__dict__, model.__dict__.get('linear'), model.linear

    def linear(name, value):
        weight = model.theta[(name+'.weight').replace('.', '__')]
        rows = math.prod(value.shape[:-1])
        entry = dict(layer=name, rows=rows, input_width=value.shape[-1], output_width=weight.shape[0],
                     macs=rows*value.shape[-1]*weight.shape[0], scope='dense_reference_forward')
        attempts.append(entry)
        result = bound(name, value)
        calls.append(entry)
        return result

    try:
        model.linear = linear
        try:
            tree = model.tree(x)
        finally:
            if had:
                model.linear = previous
            else:
                delattr(model, 'linear')
        actor_rows = [dict(layer='linear_actor', rows=math.prod(tree[k].shape[:-1]), input_width=96,
            output_width=3, macs=math.prod(tree[k].shape[:-1])*288, scope='dense_reference_forward')
            for k in ('x0', 'xt', 'xi')]
        attempts.extend(actor_rows)
        actions = model.action_probabilities(tree)
        calls.extend(actor_rows)
        greedy_actions = [torch.nn.functional.one_hot(p.argmax(-1), 3).to(p.dtype) for p in actions]
        mass = model.terminal_mass(tree, actions)
        greedy_mass = model.terminal_mass(tree, greedy_actions)
        quality = model.flat_rewards(tree, target, label)
        p0, pt, pit = (tree[k] for k in ('p0', 'pt', 'pit'))
        token_mass = torch.cat((p0, (p0[..., None]*pt).flatten(1), (p0[..., None]*pt).flatten(1),
                                p0, (p0[..., None]*pit).flatten(1)), -1)
        require(torch.isfinite(token_mass).all() and (token_mass > 0).all(), 'Dense token history underflow')
        product, support = mass/token_mass, greedy_mass > 0
        h = (mass*support).sum(-1)
        stochastic, greedy = (summary(m, quality, model.costs) for m in (mass, greedy_mass))
        return dict(tree=tree, actions=actions, actor_probabilities=actions, token_probabilities=(p0, pt, pit),
            stochastic=stochastic, greedy=greedy, mass=mass, greedy_mass=greedy_mass,
            leaf_quality=quality, leaf_utility=quality-PLAN['fee']*model.costs,
            leaf_costs=model.costs, image_tables=(tree['image0'], tree['image_i'], tree['image_ti']),
            actor_probability_product=product, agrees_with_greedy=support, h=h,
            h_greedy=(greedy_mass*product).sum(-1), tv=1-h, tv_l1=(mass-greedy_mass).abs().sum(-1)/2,
            lower=stochastic['utility']+PLAN['span']*h-PLAN['span'], work_calls=calls,
            work_attempts=attempts, actual_forward_macs=sum(row['macs'] for row in calls))
    except BaseException as error:
        error.shared_dense_work = dict(calls=calls, attempts=attempts)
        raise


def ordering(value):
    return dict(token=[p.detach().argsort(-1) for p in value['token_probabilities']],
                actor=[p.detach().argmax(-1) for p in value['actor_probabilities']])


def same_order(a, b):
    return all(torch.equal(x, y) for k in ('token', 'actor') for x, y in zip(a[k], b[k], strict=True))


def guards(value, checks, tag):
    checks.numeric(tag+'/mass_one', value['mass'].sum(-1), torch.ones(len(value['mass'])), PLAN['mass_atol'])
    checks.numeric(tag+'/greedy_mass_one', value['greedy_mass'].sum(-1), torch.ones(len(value['mass'])), PLAN['mass_atol'])
    checks.condition(tag+'/positive_mass', torch.isfinite(value['mass']).all() and (value['mass'] > 0).all())
    for i, (p, legal) in enumerate(zip(value['actor_probabilities'],
                                      ([1, 1, 1], [1, 0, 1], [1, 1, 0]), strict=True)):
        mask, ordered = torch.tensor(legal, dtype=torch.bool), p.detach().sort(-1).values
        checks.condition(tag+'/actor_'+str(i), torch.isfinite(p).all() and (p[..., mask] > 0).all()
            and (p[..., ~mask] == 0).all() and (ordered[..., -1] > ordered[..., -2]).all())
    if 'token_probabilities' in value:
        for i, p in enumerate(value['token_probabilities']):
            checks.condition(tag+'/token_'+str(i), torch.isfinite(p).all() and (p > 0).all()
                and (p.detach().sort(-1).values.diff(dim=-1) > 0).all())
    else:
        checks.condition(tag+'/confidence_order', (value['minimum_confidence_gap'] > 0).all())


def prepare(args, data, seed, cls, checks, complete, shared_complete):
    models = {name: initial(args.inputs, seed, cls) for name in PLAN['instances']}
    states = {name: state_identity(model) for name, model in models.items()}
    checks.condition(str(seed)+'/equal_initial_state', all(s == states['dense'] for s in states.values()))
    for i, a in enumerate(PLAN['instances']):
        for b in PLAN['instances'][i+1:]:
            checks.condition(f'{seed}/independent/{a}/{b}', all(p is not q and p.data_ptr() != q.data_ptr()
                for p, q in zip(models[a].parameters(), models[b].parameters(), strict=True)))
    x, target, label = batch(data, PLAN['rows'])
    require(data['id'][PLAN['rows']].tolist() == PLAN['ids'], 'Wrong existing training rows')
    require(not x.requires_grad and not target.requires_grad, 'Observations must be constant')
    values = {}
    try:
        values['dense'] = dense_reference(models['dense'], x, target, label)
        values['complete'] = complete(models['complete'], x, target, label)
        values['shared'] = shared_complete(models['shared'], x, target, label)
        reference_guards(values['dense'], checks, f'{seed}/dense_original_guards')
        for name, value in values.items():
            guards(value, checks, f'{seed}/{name}')
            actual = value['actual_training_forward_macs'] if name == 'complete' else value['actual_forward_macs']
            checks.condition(f'{seed}/{name}/work', actual == len(x)*PLAN['forward_macs_per_input'][name]
                             and actual == sum(row['macs'] for row in value['work_calls']))
        for other in ('dense', 'complete'):
            compare(values['shared'], values[other], checks, f'{seed}/shared_vs_{other}')
        for i, p in enumerate(values['shared']['token_probabilities']):
            checks.numeric(f'{seed}/shared_token_{i}', p, values['dense']['token_probabilities'][i], PLAN['probability_atol'])
        return dict(models=models, before=states, values=values, x=x, target=target, label=label, seed=seed)
    except BaseException as error:
        error.shared_prepare_evidence = dict(states=states, values=values,
            current_states={n: state_identity(m) for n, m in models.items()})
        raise


def compare(actual, expected, checks, tag):
    if 'leaf_costs' in expected:
        checks.numeric(tag+'/leaf_costs', actual['leaf_costs'], expected['leaf_costs'])
        for i, (a, b) in enumerate(zip(actual['image_tables'], expected['image_tables'], strict=True)):
            if i == 2:
                a = a[:, None, :, :].expand_as(b)
            checks.numeric(tag+'/image_'+str(i), a, b, PLAN['feature_atol'])
    for key in ('mass', 'greedy_mass', 'actor_probability_product'):
        checks.numeric(tag+'/'+key, actual[key], expected[key], PLAN['probability_atol'])
    checks.numeric(tag+'/support', actual['agrees_with_greedy'], expected['agrees_with_greedy'])
    checks.numeric(tag+'/leaf_quality', actual['leaf_quality'], expected['leaf_quality'], PLAN['reward_atol'])
    for key in ('leaf_utility', 'h', 'h_greedy', 'tv', 'tv_l1', 'lower'):
        checks.numeric(tag+'/'+key, actual[key], expected[key], PLAN['objective_atol'])
    for i, (a, b) in enumerate(zip(actual['actor_probabilities'], expected['actor_probabilities'], strict=True)):
        checks.numeric(tag+'/actor_'+str(i), a, b, PLAN['probability_atol'])
    for mode in ('stochastic', 'greedy'):
        for key in ('utility', 'quality', 'macs', 'route_probability'):
            checks.numeric(tag+'/'+mode+'/'+key, actual[mode][key], expected[mode][key], PLAN['objective_atol'])
