"""One visible root selection followed by only the chosen physical QVI route."""
import time
import numpy as np
import risk_critic as critic
from frozen_dependencies import core, q, runtime

PROFILE = 'hepta.qvi.risk-advantage.root-selector.v1.eta4.cap39'


def root_features(state, encoded):
    # Preserve original root feature words. These constants are not a new budget.
    context = np.broadcast_to([0., 37/38], (len(encoded), 2))
    return np.concatenate((core.readout(state), encoded, context), axis=1)


def infer(parameters, observed_mean, observed_images, selector, *, token_uniforms):
    started = time.perf_counter()
    critic.validate(selector)
    prepared = core.prepare(parameters, observed_images, observed_mean)
    p, observed, encoded = prepared.parameters, prepared.observed, prepared.encoded
    n = len(observed)
    draws = runtime.uniforms(token_uniforms, (n,), 'token uniforms')
    state = q.initial_state(p['body'], encoded, p['adapter'])
    features = root_features(state, encoded)
    choices, advantages = critic.choose(selector, features)
    depths = np.array([len(critic.PATHS[j]) for j in choices], dtype=np.int64)
    routes = np.zeros((n, 2), dtype=np.int64)
    for i, j in enumerate(choices):
        routes[i, :depths[i]] = critic.PATHS[j]
    charged = np.full(n, 1+critic.CRITIC_WORK, dtype=np.int64)
    mass_error, events, tick_examples, step_calls = state.validate(), 0., 0, 0
    for generation in range(2):
        active = np.flatnonzero(depths > generation)
        if not len(active):
            continue
        required = 16*(depths[active]-generation)+2
        if np.any(critic.CAP-charged[active] < required):
            raise AssertionError('Root route lacks its terminal reserve')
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
    if (not np.array_equal(charged, 7+16*depths) or np.any(charged > critic.CAP)
            or tick_examples != int(16*depths.sum())):
        raise AssertionError('Executed root route and fee ledger differ')
    result = {'profile': PROFILE, 'mode': selector.kind, 'outputs': outputs,
              'terminal_state': state.flat(), 'root_features': features,
              'predicted_advantages': advantages, 'route_indices': choices,
              'routes': routes, 'generations': depths, 'charged_work': charged,
              'controller_calls': np.ones(n, dtype=np.int64), 'controller_evaluations': n,
              'legacy_actor_evaluations': 0, 'qvi_tick_examples': tick_examples,
              'qvi_step_calls': step_calls, 'initialization_calls': 1, 'decoder_examples': n,
              'critic_dot_products': 6*n, 'critic_multiplications': 90*n,
              'critic_normalized_coordinates': 15*n, 'decisions': [],
              'expected_first_passage_events': events, 'maximum_mass_error': mass_error}
    result.update(runtime.terminal_artifacts(outputs, observed, draws))
    result['wall_seconds'] = time.perf_counter()-started
    return result
