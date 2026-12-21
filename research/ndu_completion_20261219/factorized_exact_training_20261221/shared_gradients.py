"""Three independent analytic graphs, then candidate-only restored differences."""
import time
import numpy as np
import torch
from experiment_io import npz, state_identity
from path_math import require
from qualification_paths import array
from shared_identity import PLAN
from shared_qualification import guards, ordering, same_order


def objectives(value):
    return dict(utility=value['stochastic']['utility'].mean(), h=value['h'].mean(), lower=value['lower'].mean())


def gradient_comparisons(bundle, checks, output):
    saved, gradients, comparisons = {}, {}, 0
    started = time.monotonic()
    try:
        for source, model in bundle['models'].items():
            named = list(model.named_parameters())
            require(len(named) == 18, 'Full parameter inventory')
            gradients[source] = {}
            for objective, scalar in objectives(bundle['values'][source]).items():
                values = torch.autograd.grad(scalar, [p for _, p in named], retain_graph=True, allow_unused=True)
                missing = [name for (name, _), value in zip(named, values, strict=True) if value is None]
                checks.condition(f"{bundle['seed']}/{source}/{objective}/connected", not missing, missing=missing)
                require(all(torch.isfinite(v).all() for v in values), 'Nonfinite full-law derivative')
                gradients[source][objective] = {name: v.detach().clone()
                    for (name, _), v in zip(named, values, strict=True)}
                saved.update({source+'/'+objective+'/'+name: array(v)
                              for name, v in gradients[source][objective].items()})
        # All backward calls finish before any finite-difference copy_ below.
        for objective in PLAN['objectives']:
            actual = gradients['shared'][objective]
            for source in ('dense', 'complete'):
                expected = gradients[source][objective]
                require(actual.keys() == expected.keys(), 'Different gradient names')
                for name in actual:
                    checks.numeric(f"{bundle['seed']}/gradient/{source}/{objective}/{name}",
                        actual[name], expected[name], PLAN['gradient_atol'], PLAN['gradient_rtol'])
                    comparisons += 1
        require(comparisons == 108, 'Three-objective gradient count')
        npz(output/f"gradients_{bundle['seed']}.npz", saved)
        return dict(comparisons=comparisons, seconds=time.monotonic()-started,
                    candidate_gradients=gradients['shared'])
    except BaseException as error:
        error.shared_gradient_evidence = dict(comparisons=comparisons, saved=saved, gradients=gradients,
            current_source=locals().get('source'), current_objective=locals().get('objective'),
            current_returned_gradients=locals().get('values'))
        raise


def finite_differences(bundle, analytic, checks, output, shared_complete):
    model, seed = bundle['models']['shared'], bundle['seed']
    original = {name: p.detach().clone() for name, p in model.named_parameters()}
    anchor = ordering(bundle['values']['shared'])
    rng = np.random.default_rng(seed+PLAN['direction_seed_offset'])
    before_rng = rng.bit_generator.state
    directions, points, pairs = {}, [], []
    comparisons, forward_macs = 0, 0
    started = time.monotonic()
    try:
        for name, parameter in model.named_parameters():
            raw = rng.integers(0, 2, size=tuple(parameter.shape))*2-1
            direction = torch.from_numpy(raw.astype(np.float64)/np.sqrt(parameter.numel()))
            directions[name] = array(direction)
            exact = {key: float((analytic[key][name]*direction).sum()) for key in ('utility', 'lower')}
            for step in PLAN['difference_steps']:
                sides = []
                for sign in (-1, 1):
                    try:
                        with torch.no_grad():
                            parameter.copy_(original[name]+sign*step*direction)
                            value = shared_complete(model, bundle['x'], bundle['target'], bundle['label'])
                        actual = value['actual_forward_macs']
                        forward_macs += actual
                        observed = {key: float(v) for key, v in objectives(value).items() if key != 'h'}
                        point = dict(parameter=name, step=step, sign=sign, objectives=observed,
                            work_calls=value['work_calls'], work_attempts=value['work_attempts'],
                            checks_completed=False, only_endpoint_order_was_checked=True)
                        points.append(point)
                        tag = f'{seed}/difference/{name}/{step}/{sign}'
                        guards(value, checks, tag)
                        checks.condition(tag+'/same_endpoint_order', same_order(ordering(value), anchor))
                        checks.numeric(tag+'/same_endpoint_support', value['agrees_with_greedy'],
                                       bundle['values']['shared']['agrees_with_greedy'])
                        checks.condition(tag+'/forward_work', actual == 2*PLAN['forward_macs_per_input']['shared']
                            and actual == sum(row['macs'] for row in value['work_calls']))
                        sides.append(observed)
                        point['checks_completed'] = True
                    finally:
                        with torch.no_grad():
                            parameter.copy_(original[name])
                for objective in ('utility', 'lower'):
                    difference = (sides[1][objective]-sides[0][objective])/(2*step)
                    checks.numeric(f'{seed}/difference/{name}/{step}/{objective}', difference, exact[objective],
                                   PLAN['difference_atol'], PLAN['difference_rtol'])
                    comparisons += 1
                    pairs.append(dict(parameter=name, step=step, objective=objective,
                                      difference=difference, analytic=exact[objective]))
        checks.condition(f'{seed}/difference_count', comparisons == 72 and len(points) == 72)
        npz(output/f'directions_{seed}.npz', directions)
        return dict(comparisons=comparisons, forwards=len(points), forward_macs=forward_macs,
                    points=points, pairs=pairs, direction_rng_before=before_rng,
                    direction_rng_after=rng.bit_generator.state, seconds=time.monotonic()-started)
    except BaseException as error:
        error.shared_difference_evidence = dict(comparisons=comparisons, directions=directions,
            points=points, pairs=pairs, forward_macs=forward_macs,
            direction_rng_before=before_rng, direction_rng_after=rng.bit_generator.state)
        raise
    finally:
        with torch.no_grad():
            for name, parameter in model.named_parameters():
                parameter.copy_(original[name])
        require(state_identity(model) == bundle['before']['shared'], 'Candidate parameters not exactly restored')
