"""New, explicit proposal postprocessing; the original solver return is intact.

This module does not run a solver or generate text. The caller must evaluate
every original exact margin after projection, retain this returned array, and
construct the new owner from it rather than from the raw OptimizeResult.x.
"""
from fractions import Fraction as F
import struct
import numpy as np

PARAMETERS = 6392
VARIABLES = 6393
BOX = 4.0


def project_parameters(x):
    """Return a new F64 proposal with only out-of-box parameter words changed.

    The final gamma word is not a model parameter and is never projected.
    In-box words, including signed zeros, are copied bit-for-bit. This is an
    independent candidate rule, not a relaxation of the original box gate.
    """
    if (type(x) is not np.ndarray or x.dtype.str != '<f8'
            or x.shape != (VARIABLES,) or not np.isfinite(x).all()):
        raise ValueError('Complete finite original little-endian F64 LP vector')
    projected = x.copy(order='C')
    changes = []
    for index in range(PARAMETERS):
        old = float(x[index])
        if old > BOX:
            new = BOX
        elif old < -BOX:
            new = -BOX
        else:
            continue
        projected[index] = new
        changes.append({'index': index, 'slot': index // (94 * 17),
                        'class_index': (index // 17) % 94, 'component': index % 17,
                        'old_F64_le_hex': struct.pack('<d', old).hex(),
                        'new_F64_le_hex': struct.pack('<d', new).hex(),
                        'delta_exact': F.from_float(new) - F.from_float(old)})
    projected.flags.writeable = False
    return projected, {
        'schema': 'ndu.T.closed-box-postprocessing.v1',
        'rule': 'parameter_j=min(4,max(-4,raw_parameter_j)); gamma unchanged',
        'parameter_count': PARAMETERS, 'parameter_layout': (4, 94, 17),
        'changed_words': tuple(changes), 'changed_word_count': len(changes),
        'all_unchanged_words_including_signed_zero_preserved': True,
        'raw_solver_return_mutated': False, 'gamma_projected': False,
        'requires_complete_post_projection_exact_margin_check': True,
        'automatic_adoption': False, 'hard_payload_generated': False,
        'solver_mathematical_optimality_claimed': False,
    }
