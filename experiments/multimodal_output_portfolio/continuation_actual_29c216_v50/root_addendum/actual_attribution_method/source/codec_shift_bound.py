"""Unexecuted target-free bounds on genuine, already decoded output words.

This is not a decoder, source-admission reader, hard-codec VJP or optimizer.
The caller must bind complete valid decoder returns, the same observed packet,
score definition and trial-control coefficients to genuine retained records.
No target values are arguments. All existing scientific packages are unchanged.
"""
from fractions import Fraction

LENGTHS = (None, 3072, 16000, 12288)
LIMITS = (None, (0, 255), (-32768, 32767), (0, 255))
MAX_BITS = 4096
ZERO = Fraction(0)
ONE = Fraction(1)


def rational(value):
    if (type(value) is not Fraction or
            max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS):
        raise ValueError('Bounded exact Fraction; no float/libm interpretation')
    return value


def _words(mode, before, after, missing):
    if type(mode) is not int or mode not in range(4):
        raise ValueError('Original four codec modes')
    if type(before) is not tuple or type(after) is not tuple or len(before) != len(after):
        raise ValueError('Two complete same-length decoded integer tuples')
    if (mode == 0 and len(before) > 63) or (mode != 0 and len(before) != LENGTHS[mode]):
        raise ValueError('Fixed bounded decoder dimensions')
    if type(missing) is not tuple or len(missing) > len(before):
        raise ValueError('Bounded original input-visible missing indices')
    if any(type(x) is not int for x in before + after + missing):
        raise TypeError('Integer words and indices, not booleans or floats')
    if any(not 0 <= j < len(before) for j in missing):
        raise ValueError('Missing index outside decoder dimension')
    if missing != tuple(sorted(set(missing))):
        raise ValueError('Canonical sorted unique missing indices')
    if mode == 0:
        if any(not 0 <= x <= 255 for x in before + after):
            raise ValueError('Text byte range')
        bytes(before).decode('utf-8', 'strict')
        bytes(after).decode('utf-8', 'strict')
    else:
        low, high = LIMITS[mode]
        if any(not low <= x <= high for x in before + after):
            raise ValueError('Original numeric decoder range')
    allowed = set(missing)
    if any(x != y and j not in allowed for j, (x, y) in enumerate(zip(before, after))):
        raise ValueError('A visible input value was changed')


def modality_bound(mode, before, after, missing):
    """Bound |q(after,target)-q(before,target)| for every valid fixed target.

    Text uses same-length Hamming >= edit distance. Numeric modes use the
    exact squared-error score and the original target decoder range. Zero
    proves equality of these decoded words, not a parameter neighborhood.
    """
    _words(mode, before, after, missing)
    changed = tuple(j for j, (x, y) in enumerate(zip(before, after)) if x != y)
    if mode == 0:
        bound = Fraction(len(changed), max(1, len(before)))
    else:
        low, high = LIMITS[mode]
        numerator = sum(abs(after[j] - before[j]) *
                        max(abs(after[j] + before[j] - 2 * low),
                            abs(after[j] + before[j] - 2 * high)) for j in changed)
        bound = Fraction(numerator, len(before) * (high - low) ** 2)
    # Both true qualities are in [0,1]; this is a proved bound intersection.
    bound = min(ONE, rational(bound))
    return {'mode': mode, 'absolute_quality_bound': bound,
            'changed_indices': changed, 'direction_of_quality_change_known': False,
            'target_values_consumed': 0, 'hard_derivative_claimed': False}


def bundle_bounds(before, after, missing):
    """Five bounds in (joint, T, I, A, V) order, not five quality values."""
    if any(type(v) is not tuple or len(v) != 4 for v in (before, after, missing)):
        raise ValueError('Four full decoded modalities and corresponding masks')
    returns = tuple(modality_bound(m, before[m], after[m], missing[m]) for m in range(4))
    e = tuple(v['absolute_quality_bound'] for v in returns)
    joint = rational(sum(e, ZERO) / 8 + max(e) / 2)
    return {'absolute_quality_bounds': (joint, *e), 'modality_returns': returns,
            'original_joint_formula': 'sum(q)/8+min(q)/2', 'target_values_consumed': 0}


def fixed_control_root_bounds(leaf_bounds, c0_parameters):
    """Finite-N2 hard-table perturbation bound at fixed trial controls.

    leaf_bounds: two rows, each (stop,m0-,m0+,...,m3-,m3+) of five Fractions.
    c0_parameters: two rows of four exact (a,kappa,A,span) records for this
    trial's declared real scalar graph. Caller joins source/fee/law identities;
    this function does not prove those records genuine. The two laws must be
    fixed normalized nonnegative weights. Fees, log-laws, context, temperature
    and all coefficients are fixed between the two compared hard tables.
    C0 is a*y+kappa*y^3=mean-A*tanh(z)^2. No implementation-error term is added.
    """
    if (type(leaf_bounds) is not tuple or len(leaf_bounds) != 2 or
            type(c0_parameters) is not tuple or len(c0_parameters) != 2):
        raise ValueError('Exactly the finite two-row graph')
    row_J = []
    all_H = [[], [], [], []]
    constants = []
    for bounds, parameters in zip(leaf_bounds, c0_parameters):
        if (type(bounds) is not tuple or len(bounds) != 9 or
                type(parameters) is not tuple or len(parameters) != 4):
            raise ValueError('One Stop plus eight children; four C0 cells')
        for cell in bounds:
            if type(cell) is not tuple or len(cell) != 5:
                raise ValueError('Five hard-table change bounds')
            if any(not ZERO <= rational(x) <= ONE for x in cell):
                raise ValueError('Per-leaf absolute quality bound in [0,1]')
            for m in range(4):
                all_H[m].append(cell[m + 1])
        candidates = [bounds[0][0]]
        row_constants = []
        for m, p in enumerate(parameters):
            if type(p) is not tuple or len(p) != 4:
                raise ValueError('Exact (a,kappa,A,increment span), no implicit RN rule')
            a, kappa, amplitude, span = (rational(x) for x in p)
            if a <= ZERO or kappa < ZERO or span <= ZERO:
                raise ValueError('Uniform invertibility and positive increment span')
            constant = rational((ONE + 4 * abs(amplitude) / span) / a)
            row_constants.append(constant)
            candidates.append(rational(constant * max(bounds[1 + 2*m][0], bounds[2 + 2*m][0])))
        row_J.append(max(candidates))
        constants.append(tuple(row_constants))
    return {'root_absolute_bounds': (max(row_J), *(max(v) for v in all_H)),
            'C0_uniform_constants': tuple(constants),
            'scope': 'Fixed trial controls; declared real graph; implementation gap excluded',
            'target_values_consumed': 0, 'actual_endpoint_acceptance': False}
