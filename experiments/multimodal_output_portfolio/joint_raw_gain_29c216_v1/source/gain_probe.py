"""Fixed target-free smooth scalar probe; neither quality nor recursive NDU."""
import math
import numpy as np
import modal_actuators as act
from natural400_common import owned, stable_tanh_derivative
import gain_contract as C


def evaluate(packet, tape, *, seed=None):
    if seed is not None and (type(seed) is not float or not math.isfinite(seed)):
        raise ValueError('Finite explicit scalar cotangent')
    out = tape['output']; terms = []; raw_terms = []; text_activation = None
    output_bar = [np.zeros(shape, dtype='<f8') for shape in C.SHAPES]
    for m in range(4):
        positions = act.selected_positions(packet, m, 0)
        indices = tuple((j, k) for j in positions for k in range(33, 127)) if m == 0 else positions
        selected = owned([out['outputs'][m][j] for j in indices])
        values = owned(np.tanh(selected)) if m == 0 else selected
        if m == 0: text_activation = values
        terms.append(math.fsum(float(x) for x in values) / (16 * len(indices)))
        raw_terms.append(math.fsum(float(x) for x in out['raws'][m].flat) / (2048 * out['raws'][m].size))
        if seed is not None:
            multiplier = stable_tanh_derivative(selected) if m == 0 else np.ones(len(indices), dtype='<f8')
            for k, j in enumerate(indices): output_bar[m][j] = seed * float(multiplier[k]) / (16 * len(indices))
    boundary_term = math.fsum(float(x) for x in out['state'].boundary.flat) / (256 * 8)
    result = {'forward_identity': tape['identity'], 'modal_terms': tuple(terms),
        'raw_terms': tuple(raw_terms), 'boundary_term': boundary_term,
        'text_activation': text_activation,
        'value': .5 + math.fsum(terms + raw_terms + [boundary_term]),
        'hard_utility': False, 'training_objective': False, 'seed': seed}
    if seed is not None:
        raw_bar = tuple(owned(np.full(shape, seed/(2048*np.prod(shape)), dtype='<f8')) for shape in C.SHAPES)
        state_bar = {name: owned(np.zeros(shape, dtype='<f8')) for name, shape in zip(C.STATE_NAMES, C.STATE_SHAPES)}
        state_bar['boundary'] = owned(np.full((1,8), seed/(256*8), dtype='<f8'))
        result['output_bar'] = tuple(owned(v) for v in output_bar)
        result['raw_bar'] = raw_bar; result['state_bar'] = state_bar
    return result
