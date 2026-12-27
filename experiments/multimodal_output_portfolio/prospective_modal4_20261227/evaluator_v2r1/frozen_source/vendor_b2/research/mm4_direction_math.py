"""Bounded proposal directions. Never a claimed hard codec/NDU gradient."""
import math
from fractions import Fraction as F
import numpy as np
import natural400_adaptive_actor_core as core
import modal_actuators as actuator
from natural400_common import checked, owned, finite_all


def target_raw(modality, positions, decoded):
    if (type(modality) is not int or modality not in (1, 2, 3)
            or type(positions) is not tuple or not 1 <= len(positions) <= 8000
            or tuple(sorted(set(positions))) != positions
            or type(decoded) is not tuple or len(decoded) != 3 or decoded[0] is not True
            or type(decoded[1]) is not tuple
            or len(decoded[1]) != (3072, 16000, 12288)[modality - 1]):
        raise ValueError('Actual complete numeric target and fixed input positions')
    lower, upper = (-32768, 32767) if modality == 2 else (0, 255)
    if any(type(j) is not int or not 0 <= j < len(decoded[1]) for j in positions):
        raise ValueError('Original selected numeric positions')
    codes = tuple(decoded[1][j] for j in positions)
    if any(type(x) is not int or not lower <= x <= upper for x in codes):
        raise ValueError('Original integer codec range')
    scale = 32767.0 if modality == 2 else 127.5
    normalized = tuple(x / scale if modality == 2 else x / scale - 1.0 for x in codes)
    cap = math.tanh(4.0)
    clipped = tuple(min(cap, max(-cap, x)) for x in normalized)
    atanh_return = owned([math.atanh(x) for x in clipped])
    raw = owned(np.clip(atanh_return, -4.0, 4.0))
    return {'modality': modality, 'positions': positions, 'integer_targets': codes,
            'normalized': normalized, 'clipped_normalized': clipped, 'atanh_return': atanh_return, 'raw': raw,
            'atanh_calls': len(positions), 'cap_tanh_calls': 1, 'max_raw': 4.0,
            'clipped_count': sum(a != b for a, b in zip(normalized, clipped)),
            'final_raw_box_projection_words': int(np.count_nonzero(atanh_return.view(np.uint64) != raw.view(np.uint64))),
            'unrepresentable_minus32768_count': sum(x == -32768 for x in codes) if modality == 2 else 0,
            'codec_32767_vs_visible_stencil_32768_distinguished': True,
            'proposal_only_not_exact_hard_quality_target': True}


def numeric_direction(tape, desired, *, sample_weight, retain_partial):
    m = tape['modality']
    if (m not in (1, 2, 3) or type(sample_weight) is not float
            or not 0 < sample_weight <= 1 or not callable(retain_partial)
            or desired['positions'] != tape['positions'] or desired['modality'] != m):
        raise ValueError('Finite actual tape and fixed sample weighting')
    n = len(tape['positions']); slots = actuator.BLOCK_SIZES[m]
    checked(tape['design'], (n, 18), 'actual residual design')
    checked(tape['new_raw'], (n,), 'actual pre-tanh words')
    checked(desired['raw'], (n,), 'bounded transformed target')
    if tape['slots'] != tuple(j % slots for j in range(n)):
        raise ValueError('The same shared slot map must be differentiated')
    weight = np.zeros((slots, 18), dtype='<f8'); bias = np.zeros(slots, dtype='<f8')
    errors = np.zeros(n, dtype='<f8'); clipped = np.zeros(n, dtype='<f8')
    losses = np.zeros(n, dtype='<f8'); completed = 0
    try:
        for j, slot in enumerate(tape['slots']):
            error = float(desired['raw'][j]) - float(tape['new_raw'][j])
            errors[j] = error; clipped[j] = min(1.0, max(-1.0, error))
            losses[j] = 0.5 * error * error if abs(error) <= 1 else abs(error) - 0.5
            scale = sample_weight * tape['owner'].beta * float(clipped[j]) / n
            weight[slot] += scale * tape['design'][j]; bias[slot] += scale
            completed = j + 1
        finite_all((weight, bias, errors, clipped, losses))
    except BaseException as error:
        retain_partial({'phase': 'numeric_proposal_failed_prefix', 'completed': completed,
                        'weight': weight, 'bias': bias, 'errors': errors,
                        'clipped_errors': clipped, 'losses': losses,
                        'error': (type(error).__name__, str(error))})
        raise
    return {'modality': m, 'weight': owned(weight), 'bias': owned(bias),
            'errors': owned(errors), 'clipped_errors': owned(clipped), 'losses': owned(losses),
            'sample_weight': sample_weight, 'coordinates': n, 'completed': completed,
            'scope': 'negative fixed-feature Huber raw-regression gradient, evaluated in F64',
            'hard_NDU_or_codec_gradient': False}


def text_direction(tape, alignment, *, sample_weight):
    selected = tape.selected_positions
    if (type(sample_weight) is not float or not 0 < sample_weight <= 1
            or type(alignment) is not dict or alignment['selected_positions'] != selected
            or type(alignment['labels']) is not tuple or len(alignment['labels']) != len(selected)
            or not 0 <= len(selected) <= 4):
        raise ValueError('Actual text tape and fixed finite-label proposal')
    checked(tape.features, (16,), 'current actual readout words')
    checked(tape.text_output, (64, 257), 'actual residual text logits')
    weight = np.zeros((4, 94, 16), dtype='<f8'); bias = np.zeros((4, 94), dtype='<f8')
    rows = []
    for slot, (offset, label) in enumerate(zip(selected, alignment['labels'])):
        if type(label) is not int or not 33 <= label <= 126:
            raise ValueError('ASCII target class in original hard decoder domain')
        logits = tape.text_output[offset, 33:127]
        shifted = logits - logits.max()
        exponentials = np.exp(shifted); probability = exponentials / exponentials.sum()
        residual = -probability; residual[label - 33] += 1.0
        bar = tape.owner.beta * sample_weight / max(1, len(selected)) * residual
        weight[slot] = bar[:, None] * tape.features[None, :]; bias[slot] = bar
        rows.append({'slot': slot, 'offset': offset, 'label': label, 'logits': owned(logits),
                     'shifted': owned(shifted), 'exp_return': owned(exponentials),
                     'probability': owned(probability), 'residual': owned(residual), 'affine_bar': owned(bar)})
    finite_all((weight, bias))
    return {'weight': owned(weight), 'bias': owned(bias), 'rows': tuple(rows),
            'sample_weight': sample_weight, 'exp_calls': len(selected),
            'scope': 'negative ASCII cross-entropy gradient at fixed features for finite DP labels',
            'joint_shared_realizability_proved': False, 'hard_NDU_or_codec_gradient': False}


def drive_contrast(scores):
    if type(scores) is not tuple or len(scores) != 2:
        raise ValueError('Two complete baseline hard-score rows')
    checked(core.DELTA, (5,), 'original fixed drive direction')
    contrasts = []
    for m in range(4):
        differences = tuple(row['scores']['paid', m, 1]['joint'] - row['scores']['paid', m, -1]['joint']
                            for row in scores)
        if any(type(x) is not F or not -1 <= x <= 1 for x in differences):
            raise ValueError('Actual exact joint gross contrast')
        contrasts.append(sum(differences, F()) / 2)
    direction = owned(np.asarray([float(x) * core.DELTA for x in contrasts], dtype='<f8'))
    return {'drive_raw': direction, 'exact_mean_signed_gross_contrasts': tuple(contrasts),
            'scope': 'preregistered finite branch-contrast heuristic along DELTA',
            'physical_gradient_or_finite_difference_qualification': False,
            'new_counterfactual_generation': False, 'hard_NDU_gradient': False}


def normalize(directions):
    if type(directions) is not dict:
        raise TypeError('All simultaneous proposal blocks')
    values = {}; maxima = {}
    for name, a in directions.items():
        if type(name) is not str or type(a) is not np.ndarray or a.dtype.str != '<f8':
            raise TypeError('Explicit named F64 block')
        finite_all((a,)); peak = float(np.max(np.abs(a)))
        maxima[name] = peak
        values[name] = owned(np.zeros_like(a) if peak == 0 else a / peak)
        if np.any(np.abs(values[name]) > 1):
            raise ValueError('Normalized finite proposal domain')
    return {'directions': values, 'block_linf_norms': maxima,
            'zero_directions_preserved': True, 'step_adapted_from_quality': False,
            'hard_NDU_gradient_claimed': False}
