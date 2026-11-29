"""Conditional inner/outer Q147 policy cells; no inference or optimizer."""
from fractions import Fraction
import math
from exact_dag_certificate import TERMINAL, pair, validate

WIDTH, COORDINATES, MAX_ROWS = 49, 147, 200000
U, ETA = Fraction(1, 1 << 53), Fraction(1, 1 << 1074)
ROUNDINGS, TIE_MARGIN = 98, Fraction.from_float(1e-8)
DENOMINATOR = 1 - ROUNDINGS * U
GAMMA = ROUNDINGS * U / DENOMINATOR
MAX_FINITE = Fraction.from_float(float.fromhex("0x1.fffffffffffffp+1023"))


def charge(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("finite represented numeric word required")
    return Fraction.from_float(float(value))


def outward(value, direction):
    """A finite binary64 lower/upper enclosure of an exact rational."""
    if direction not in ("lower", "upper"):
        raise ValueError("explicit rounding direction required")
    result = float(value)
    if not math.isfinite(result):
        raise OverflowError("no finite directed RHS enclosure")
    exact = Fraction.from_float(result)
    if direction == "lower" and exact > value:
        result = math.nextafter(result, -math.inf)
    if direction == "upper" and exact < value:
        result = math.nextafter(result, math.inf)
    if not math.isfinite(result):
        raise OverflowError("directed RHS overflow")
    return result


def positive_support(checked, actions, work, budget):
    n, order, initial, _, _, edges, _, _ = checked
    reached = [False] * n
    reached[initial] = True
    for node in order:
        charge(work, budget, "support_nodes")
        if reached[node] and actions[node] not in TERMINAL:
            for probability, after, _ in edges[node][actions[node] - 1]:
                charge(work, budget, "support_edges")
                if probability > 0:
                    reached[after] = True
    return [node for node in order if reached[node]]


def row_enclosures(q, hidden, radius_l1_upper, work, budget):
    """Uniform error over final represented heads in the original exact ball."""
    h = [rational(v) for v in hidden]
    if len(h) != WIDTH or h[-1] != 1 or any(abs(v) > 1 for v in h):
        raise ValueError("original tanh48 plus exact bias1 hidden profile")
    h_l1 = sum(map(abs, h), Fraction(0))
    anchor, errors = [], []
    for row in q:
        charge(work, budget, "exact_dot_enclosures")
        products = [a * b for a, b in zip(row, h)]
        total_bound = sum(map(abs, products), Fraction(0)) + radius_l1_upper * h_l1
        error = GAMMA * total_bound + ROUNDINGS * ETA / DENOMINATOR
        if total_bound + error >= MAX_FINITE:
            raise OverflowError("uniform intermediate finite-range premise unproved")
        anchor.append(sum(products, Fraction(0)))
        errors.append(error)
    return anchor, errors


def build_cell(graph, hidden, terminal_scores, desired, parent_q, work, budget):
    """Return dense exact-dyadic A and directed F64 bounds for one support cell.

    Parent Q is three rows of49 represented F64 words. The caller must authenticate
    graph/H/cached terminal scores/UB policy, numeric mode and all original pins.
    Returned rows concern exact final-head minus parent-head differences; solver
    deltas are not automatically those represented differences.
    """
    charge(work, budget, "graph_validation_attempts")
    checked = validate(graph, desired, desired)
    n, _, _, masks, _, _, _, _ = checked
    charge(work, budget, "graph_validations_completed")
    if len(hidden) != n or len(terminal_scores) != n:
        raise ValueError("complete bound hidden/terminal arrays required")
    if len(parent_q) != 3 or any(len(row) != WIDTH for row in parent_q):
        raise ValueError("original shared Q147 shape")
    charge(work, budget, "parent_q_words", COORDINATES)
    q = [[rational(v) for v in row] for row in parent_q]
    radius_squared = sum((v * v for row in q for v in row), Fraction(0)) / 4
    radius_l1_upper = sum((abs(v) for row in q for v in row), Fraction(0)) / 2
    support = positive_support(checked, desired, work, budget)
    matrix, inner, outer, identities = [], [], [], []
    for node in support:
        charge(work, budget, "support_constraint_nodes")
        fixed = [rational(v) for v in terminal_scores[node]]
        if len(fixed) != 3 or fixed[0] != 0 or fixed[1] != -fixed[2] or abs(fixed[1]) > 1:
            raise ValueError("actual fixed zero/antisymmetric terminal scores")
        fixed_scores = dict(zip(TERMINAL, fixed))
        legal_terminals = [a for a in TERMINAL if masks[node][a]]
        if not legal_terminals:
            raise ValueError("original legal fixed terminal required")
        winner = desired[node]
        terminal_winner = max(legal_terminals, key=lambda a: (fixed_scores[a], -a))
        if winner in TERMINAL and winner != terminal_winner:
            raise ValueError("requested fixed terminal cannot win under original tie order")
        anchor, errors = row_enclosures(q, hidden[node], radius_l1_upper, work, budget)
        scores = [fixed[0], *anchor, fixed[1], fixed[2]]
        epsilon = [Fraction(0), *errors, Fraction(0), Fraction(0)]
        h = [float(v) for v in hidden[node]]
        for rival in range(6):
            if rival == winner or not masks[node][rival]:
                continue
            charge(work, budget, "legal_rival_comparisons")
            if winner in TERMINAL and rival in TERMINAL:
                charge(work, budget, "fixed_rival_relations_reused")
                continue
            if work.get("affine_rows", 0) >= MAX_ROWS:
                raise OverflowError("fixed policy-cell row cap")
            row = [0.0] * COORDINATES
            if winner not in TERMINAL:
                row[(winner-1)*WIDTH:winner*WIDTH] = h
            if rival not in TERMINAL:
                row[(rival-1)*WIDTH:rival*WIDTH] = [-v for v in h]
            center = scores[rival] - scores[winner]
            error = epsilon[winner] + epsilon[rival]
            strict = TIE_MARGIN if winner > rival else Fraction(0)
            matrix.append(row)
            inner.append(outward(center + error + strict, "upper"))
            outer.append(outward(center - error, "lower"))
            identities.append(dict(node=node, winner=winner, rival=rival,
                strict_tie_margin_required=winner > rival))
            charge(work, budget, "affine_rows")
    return dict(matrix=matrix, inner_rhs=inner, outer_rhs=outer,
        identities=identities, support=support, radius_squared=pair(radius_squared),
        radius_l1_upper=pair(radius_l1_upper), conditional_numeric_premises=True,
        halfspaces_bind_final_represented_head_difference=True,
        no_actual_head_validated=True, no_global_optimality_claim=True)
