"""Independent root-tree composition around the unchanged full-law QVI primitives."""
import math
from tree400_codec import ROUTES, bits, number, validate


def choose(nodes, root_features):
    validate(nodes)
    if len(root_features) != 15 or any(not math.isfinite(float(value)) for value in root_features):
        raise ValueError('Fifteen finite root features required')
    path, index = [], 0
    while nodes[index][0] == 'test':
        _, feature, word, left, right = nodes[index]
        observed, threshold = float(root_features[feature]), number(word)
        go_left = observed <= threshold
        path.append({'node_index': index, 'feature': feature, 'observed_bits': bits(observed),
                     'threshold_bits': word, 'comparison_code': int(go_left)})
        index = left if go_left else right
    return index, nodes[index][1], path


def forward(parameters, mean, observed, uniform, nodes, modules):
    import numpy as np
    _, _, core, q, runtime, _ = modules
    validate(nodes)
    if not math.isfinite(uniform) or not 0 <= uniform < 1:
        raise ValueError('Finite terminal uniform in [0,1) required')
    prepared = core.prepare(parameters, observed[None], mean)
    p, encoded = prepared.parameters, prepared.encoded
    state = q.initial_state(p['body'], encoded, p['adapter'])
    initial = state.flat()[0].copy()
    root = np.r_[core.readout(state)[0], encoded[0], 0., 37/38]
    leaf, route_index, path = choose(nodes, root)
    route = ROUTES[route_index]
    events, mass_error = np.zeros(8), state.validate()
    for action in route:
        driver = encoded+prepared.offsets[action-1]
        for _ in range(16):
            tick = q.step(p['body'], state, driver)
            state = tick.state
            events += tick.events[0]
            mass_error = max(mass_error, state.validate())
    outputs = runtime.decode(p, core.readout(state))
    result = {'initial_state': initial, 'terminal_state': state.flat()[0].copy(),
              'root_features': root, 'encoded': encoded[0].copy(), 'outputs': outputs,
              'boundary_features': core.readout(state)[0], 'event_count': events,
              'maximum_mass_error': mass_error, 'leaf_index': leaf,
              'route_index': route_index, 'route': list(route), 'path': path,
              'charged_units': 3+16*len(route)+len(path)}
    result.update(runtime.terminal_artifacts(outputs, prepared.observed, np.array([uniform])))
    return result
