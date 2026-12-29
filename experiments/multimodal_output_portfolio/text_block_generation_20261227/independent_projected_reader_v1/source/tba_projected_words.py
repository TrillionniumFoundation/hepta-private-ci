"""Independent saved-word postprojection audit; no solver/candidate execution."""
from fractions import Fraction as F
import hashlib
import struct
import numpy as np
from tba_words import same


def checked_projected_words(raw, audit, check, label):
    """Verify the new rule independently, including signed zeros and gamma.

    Caller separately binds the unmodified raw solver return and every
    original constraint. This function is for the new reader profile only.
    """
    x = raw.get('x')
    eligible = (raw.get('status') == 0 and raw.get('success') is True
                and type(x) is np.ndarray and x.dtype.str == '<f8'
                and x.shape == (6393,) and bool(np.isfinite(x).all())
                and 0 < float(x[-1]) <= 4)
    if not eligible:
        check(label + ': no fabricated projection for ineligible return',
              'projected_x' not in audit and 'parameter_projection' not in audit)
        return None
    result = x.copy(order='C')
    changes = []
    for index in range(6392):
        old = float(x[index])
        new = 4.0 if old > 4.0 else (-4.0 if old < -4.0 else old)
        before, after = struct.pack('<d', old), struct.pack('<d', new)
        if before != after:
            result[index] = new
            changes.append({'index': index, 'slot': index // (94 * 17),
                'class_index': (index // 17) % 94, 'component': index % 17,
                'old_F64_le_hex': before.hex(), 'new_F64_le_hex': after.hex(),
                'delta_exact': F.from_float(new) - F.from_float(old)})
    projection = {'schema': 'ndu.T.closed-box-postprocessing.v1',
        'rule': 'parameter_j=min(4,max(-4,raw_parameter_j)); gamma unchanged',
        'parameter_count': 6392, 'parameter_layout': (4, 94, 17),
        'changed_words': tuple(changes), 'changed_word_count': len(changes),
        'all_unchanged_words_including_signed_zero_preserved': True,
        'raw_solver_return_mutated': False, 'gamma_projected': False,
        'requires_complete_post_projection_exact_margin_check': True,
        'automatic_adoption': False, 'hard_payload_generated': False,
        'solver_mathematical_optimality_claimed': False}
    y = audit.get('projected_x')
    check(label + ': all projected words independently matched',
          type(y) is np.ndarray and y.dtype.str == '<f8'
          and y.shape == (6393,) and same(result, y))
    check(label + ': complete projection record',
          same(projection, audit.get('parameter_projection')))
    check(label + ': original gamma word and adopted parameter box',
          y[-1:].tobytes() == x[-1:].tobytes()
          and bool(np.isfinite(y).all()) and bool(np.all(np.abs(y[:6392]) <= 4)))
    check(label + ': raw gamma is a saved proposal word only',
          type(audit.get('saved_solver_gamma')) is float
          and struct.pack('<d', audit['saved_solver_gamma']) == x[-1:].tobytes())
    return y
