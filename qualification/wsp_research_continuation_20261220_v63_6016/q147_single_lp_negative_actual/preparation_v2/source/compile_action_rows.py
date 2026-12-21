"""SOURCE_ONLY: exact action-row definitions; no module-level data or solver work."""
from dataclasses import dataclass
from fractions import Fraction

TARGETS = {
    (66, 'exposed128_iid_17', 251): (1, 4),
    (75, 'exposed128_iid_26', 117): (3, 5),
    (80, 'exposed128_iid_31', 20): (2, 1),
    (90, 'exposed128_iid_41', 8): (1, 2),
    (104, 'exposed128_iid_55', 116): (2, 1),
    (112, 'exposed128_iid_63', 30): (2, 1),
}
TERMINAL = (0, 4, 5)
CONTINUATION = (1, 2, 3)


@dataclass(frozen=True)
class State:
    ordinal: int
    case_id: str
    state: int
    phi: tuple
    fixed_scores: tuple
    legal_mask: int
    e6_action: int


@dataclass(frozen=True)
class Row:
    state_identity: tuple
    target: int
    opponent: int
    terms: tuple
    rhs: Fraction
    strict: bool


def require(condition, text):
    if not condition:
        raise ValueError(text)


def compile_rows(states, record_row, check_budget):
    """Caller authenticates the full union masks and original producers first.

    No row may be dropped for slack, constant status or repeated hidden words.
    record_row is a bounded create-only writer, not a scientific callback.
    """
    require(len(states) == 1569, 'fixed full union axis')
    output, constant_failures, seen = [], [], set()
    previous = None
    counts = {'states': 0, 'new_target_states': 0, 'retained_e6_states': 0,
              'comparison_rows': 0, 'strict_rows': 0,
              'coefficient_copies_or_sign_changes': 0, 'constant_rows': 0,
              'constant_rhs_subtractions': 0, 'dot_products': 0}
    for s in states:
        check_budget()
        identity = (s.ordinal, s.case_id, s.state)
        order = (s.ordinal, s.state)
        require(previous is None or previous < order, 'unique original state order')
        previous = order
        require(len(s.phi) == 49 and all(type(x) is Fraction for x in s.phi)
                and s.phi[-1] == 1, '48 exact saved H words and bias one')
        require(len(s.fixed_scores) == 3 and all(type(x) is Fraction for x in s.fixed_scores)
                and s.fixed_scores[0] == 0, 'fixed terminal scores 0/4/5')
        require(type(s.legal_mask) is int and 1 <= s.legal_mask < 64,
                'original nonempty six-action mask')
        require(type(s.e6_action) is int and s.e6_action in range(6)
                and s.legal_mask & (1 << s.e6_action), 'saved E6 legal action')
        if identity in TARGETS:
            old, target = TARGETS[identity]
            require(s.e6_action == old, 'frozen six target provenance')
            seen.add(identity)
            counts['new_target_states'] += 1
        else:
            target = s.e6_action
            counts['retained_e6_states'] += 1
        require(s.legal_mask & (1 << target), 'frozen target legal')
        fixed = dict(zip(TERMINAL, s.fixed_scores))
        for opponent in range(6):
            if opponent == target or not s.legal_mask & (1 << opponent):
                continue
            terms = []
            if target in CONTINUATION:
                terms.extend(((target-1)*49+j, x) for j, x in enumerate(s.phi))
            if opponent in CONTINUATION:
                terms.extend(((opponent-1)*49+j, -x) for j, x in enumerate(s.phi))
            ct = fixed[target] if target in TERMINAL else Fraction(0)
            ca = fixed[opponent] if opponent in TERMINAL else Fraction(0)
            row = Row(identity, target, opponent, tuple(terms), ca-ct,
                      target > opponent)
            counts['constant_rhs_subtractions'] += 1
            counts['comparison_rows'] += 1
            counts['strict_rows'] += int(row.strict)
            counts['coefficient_copies_or_sign_changes'] += len(terms)
            if not terms:
                counts['constant_rows'] += 1
                passed = 0 > row.rhs if row.strict else 0 >= row.rhs
                if not passed:
                    constant_failures.append(row)
            record_row(row)
            output.append(row)
        counts['states'] += 1
    require(seen == set(TARGETS), 'all six original targets represented')
    require(counts['retained_e6_states'] == 1563, 'fixed retention size')
    require(counts['comparison_rows'] <= 7845
            and counts['coefficient_copies_or_sign_changes'] <= 768810,
            'frozen assembly caps')
    return tuple(output), tuple(constant_failures), counts


def exact_candidate_comparisons(rows, q147, record_check, check_budget):
    """Only after stored F32 words have been independently lifted exactly."""
    require(len(q147) == 147 and all(type(x) is Fraction for x in q147),
            '147 exact stored F32 values')
    failed = []
    counts = {'comparison_rows': 0, 'products': 0, 'accumulations': 0,
              'strict_comparisons': 0, 'closed_comparisons': 0}
    for index, row in enumerate(rows):
        check_budget()
        value = Fraction(0)
        for j, a in row.terms:
            value += a*q147[j]
            counts['products'] += 1
            counts['accumulations'] += 1
        passed = value > row.rhs if row.strict else value >= row.rhs
        record_check(index, value, row.rhs, row.strict, passed)
        if not passed:
            failed.append(index)
        counts['comparison_rows'] += 1
        counts['strict_comparisons' if row.strict else 'closed_comparisons'] += 1
    return tuple(failed), counts


def exact_original_geometry(q147, fixed_b49, parent196, outer_lower147,
                            outer_upper147, record_coordinate, check_budget):
    """Caller binds exact original domain; this routine does not choose it.

    Finite F32 encoding, signed-zero contract and fixed non-Q original words
    are separate gates. P196 is not R3/e6. Scalar family intervals are not
    accepted as a new full-dimensional box.
    """
    groups = ((q147,147),(fixed_b49,49),(parent196,196),
              (outer_lower147,147),(outer_upper147,147))
    require(all(len(x)==n and all(type(v) is Fraction for v in x) for x,n in groups),
            'exact original full-domain inputs')
    norm_squared = Fraction(0)
    bad_box = []
    head = tuple(q147)+tuple(fixed_b49)
    for j in range(196):
        check_budget()
        delta = head[j]-parent196[j]
        term = delta*delta
        norm_squared += term
        box_pass = None
        if j < 147:
            require(outer_lower147[j] <= outer_upper147[j], 'original nonempty box')
            box_pass = outer_lower147[j] <= head[j] <= outer_upper147[j]
            if not box_pass:
                bad_box.append(j)
        record_coordinate(j, term, box_pass)
    return {'original_parent196_radius_squared': Fraction(16),
            'full196_norm_squared': norm_squared,
            'original_R4_pass': norm_squared <= 16,
            'outer_box_failed_coordinates': tuple(bad_box),
            'geometry_passed': not bad_box and norm_squared <= 16,
            'squared_terms': 196, 'outer_box_coordinate_checks': 147}
