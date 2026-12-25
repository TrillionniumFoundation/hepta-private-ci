"""Pay each visited binary test, then execute only its selected physical route."""
import time
import numpy as np
import fee_tree as trees
from fee_dependencies import core, prior_inference, q, runtime

PROFILE = 'hepta.qvi.fee-aware-tree.v1.eta4.cap39'


def infer(parameters, observed_mean, observed_images, selector, *, token_uniforms):
    started = time.perf_counter()
    trees.validate(selector)
    prepared = core.prepare(parameters, observed_images, observed_mean)
    p, observed, encoded = prepared.parameters, prepared.observed, prepared.encoded
    count = len(observed)
    draws = runtime.uniforms(token_uniforms, (count,), 'token uniforms')
    state = q.initial_state(p['body'], encoded, p['adapter'])
    feature = prior_inference.root_features(state, encoded)
    selection = trees.choose(selector, feature)
    choices, test_depth = selection['route_indices'], selection['tree_depth']
    depths = np.array([len(trees.PATHS[j]) for j in choices], dtype=np.int64)
    routes = np.zeros((count, 2), dtype=np.int64)
    for row, route in enumerate(choices):
        routes[row, :depths[row]] = trees.PATHS[route]
    charged = 1+test_depth.copy()
    mass_error, events, tick_examples, step_calls = state.validate(), 0., 0, 0
    for generation in range(2):
        active = np.flatnonzero(depths > generation)
        if not len(active):
            continue
        if np.any(trees.CAP-charged[active] < 16*(depths[active]-generation)+2):
            raise AssertionError('A selected route lacks its final paired-head reserve')
        local = q.State(*(a[active].copy() for a in state.arrays()))
        driver = encoded[active]+prepared.offsets[routes[active, generation]-1]
        for _ in range(16):
            tick = q.step(p['body'], local, driver)
            local = tick.state
            tick_examples += len(active)
            step_calls += 1
            events += float(tick.events.sum())
            mass_error = max(mass_error, local.validate())
        for destination, source in zip(state.arrays(), local.arrays()):
            destination[active] = source
        charged[active] += 16
    outputs = runtime.decode(p, core.readout(state))
    charged += 2
    if (not np.array_equal(charged, 3+16*depths+test_depth) or np.any(charged > trees.CAP)
            or tick_examples != int(16*depths.sum())):
        raise AssertionError('Physical execution and paid tree visits differ')
    result = {'profile': PROFILE, 'mode': selector.kind, 'outputs': outputs,
              'terminal_state': state.flat(), 'root_features': feature, **selection,
              'routes': routes, 'generations': depths, 'charged_work': charged,
              'controller_calls': test_depth.copy(), 'controller_evaluations': int(test_depth.sum()),
              'tree_tests': int(test_depth.sum()), 'legacy_actor_evaluations': 0,
              'linear_critic_evaluations': 0, 'qvi_tick_examples': tick_examples,
              'qvi_step_calls': step_calls, 'initialization_calls': 1, 'decoder_examples': count,
              'decisions': [], 'expected_first_passage_events': events, 'maximum_mass_error': mass_error}
    result.update(runtime.terminal_artifacts(outputs, observed, draws))
    result['wall_seconds'] = time.perf_counter()-started
    return result
