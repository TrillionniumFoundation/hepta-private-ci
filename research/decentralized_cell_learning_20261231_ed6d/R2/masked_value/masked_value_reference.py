"""Exact synthetic reference for selected-action squared-loss statistics.

No production schema, trainer, propensity correction, or authority is defined.
Contracts declare a frozen representation; this module cannot authenticate it.
"""

from dataclasses import dataclass
from fractions import Fraction


def require_rational(value):
    if type(value) not in (int, Fraction):
        raise ValueError("only exact int/Fraction inputs are accepted")
    return Fraction(value)


def vector(values, width):
    if type(values) is not tuple or len(values) != width:
        raise ValueError("vector width/type mismatch")
    return tuple(require_rational(value) for value in values)


@dataclass(frozen=True)
class Contract:
    representation_id: str
    feature_units: tuple[str, ...]
    outcome_unit: str
    actions: tuple[str, ...]
    ridge: Fraction
    prior: tuple[tuple[Fraction, ...], ...]

    def __post_init__(self):
        if not self.representation_id or not self.outcome_unit:
            raise ValueError("representation and outcome unit are required")
        if not self.feature_units or not all(self.feature_units):
            raise ValueError("feature units define a nonempty fixed width")
        if not self.actions or not all(self.actions) or len(set(self.actions)) != len(self.actions):
            raise ValueError("action IDs must be nonempty and unique")
        if type(self.feature_units) is not tuple or type(self.actions) is not tuple:
            raise ValueError("immutable ordered contract fields are required")
        if require_rational(self.ridge) <= 0:
            raise ValueError("this reference requires strictly positive ridge")
        if type(self.prior) is not tuple or len(self.prior) != len(self.actions):
            raise ValueError("one prior vector per action is required")
        for weights in self.prior:
            vector(weights, self.width)

    @property
    def width(self):
        return len(self.feature_units)


@dataclass(frozen=True)
class Observation:
    event_id: str
    selected_action: str
    features: tuple[Fraction, ...]
    outcome: Fraction | None


@dataclass(frozen=True)
class ActionMoments:
    selected_count: int
    observed_count: int
    gram: tuple[tuple[Fraction, ...], ...]
    rhs: tuple[Fraction, ...]
    target_energy: Fraction


@dataclass(frozen=True)
class Summary:
    contract: Contract
    seen_event_ids: frozenset[str]
    moments: tuple[ActionMoments, ...]


@dataclass(frozen=True)
class Fit:
    status: str
    observed_count: int
    weights: tuple[Fraction, ...] | None


def accumulate(contract, rows):
    """Accumulate only available outcomes for the selected action.

    Missing-outcome rows still retain their event IDs and selection counts, so
    they cannot be silently reused or merged twice. Prior precision is excluded.
    """
    d = contract.width
    zero = Fraction(0)
    grams = [[[zero for _ in range(d)] for _ in range(d)] for _ in contract.actions]
    rhs = [[zero for _ in range(d)] for _ in contract.actions]
    energies = [zero for _ in contract.actions]
    selected = [0 for _ in contract.actions]
    observed = [0 for _ in contract.actions]
    seen = set()
    for row in rows:
        if type(row.event_id) is not str or not row.event_id or row.event_id in seen:
            raise ValueError("empty or duplicate event identity")
        if row.selected_action not in contract.actions:
            raise ValueError("selected action is outside the contract")
        h = vector(row.features, d)
        action = contract.actions.index(row.selected_action)
        outcome = None if row.outcome is None else require_rational(row.outcome)
        seen.add(row.event_id)
        selected[action] += 1
        if outcome is None:
            continue
        observed[action] += 1
        energies[action] += outcome * outcome
        for i in range(d):
            rhs[action][i] += h[i] * outcome
            for j in range(d):
                grams[action][i][j] += h[i] * h[j]
    return Summary(
        contract,
        frozenset(seen),
        tuple(
            ActionMoments(selected[a], observed[a], tuple(map(tuple, grams[a])), tuple(rhs[a]), energies[a])
            for a in range(len(contract.actions))
        ),
    )


def merge(left, right):
    """Exact addition for disjoint shards with an identical declared contract."""
    if left.contract != right.contract:
        raise ValueError("frozen representation/unit/action/prior contract mismatch")
    if not left.seen_event_ids.isdisjoint(right.seen_event_ids):
        raise ValueError("overlapping event identities")
    d = left.contract.width
    return Summary(
        left.contract,
        left.seen_event_ids | right.seen_event_ids,
        tuple(
            ActionMoments(
                a.selected_count + b.selected_count,
                a.observed_count + b.observed_count,
                tuple(tuple(a.gram[i][j] + b.gram[i][j] for j in range(d)) for i in range(d)),
                tuple(a.rhs[i] + b.rhs[i] for i in range(d)),
                a.target_energy + b.target_energy,
            )
            for a, b in zip(left.moments, right.moments, strict=True)
        ),
    )


def normal_equations(summary, action_id):
    """Add one prior, after merging data-only sufficient statistics."""
    c = summary.contract
    a = c.actions.index(action_id)
    m = summary.moments[a]
    matrix = tuple(
        tuple(m.gram[i][j] + (c.ridge if i == j else 0) for j in range(c.width))
        for i in range(c.width)
    )
    target = tuple(m.rhs[i] + c.ridge * c.prior[a][i] for i in range(c.width))
    return matrix, target


def solve(matrix, target):
    """Small exact Gauss-Jordan solve, with deterministic nonzero pivots."""
    n = len(target)
    if len(matrix) != n or any(len(row) != n for row in matrix):
        raise ValueError("normal equation shape mismatch")
    rows = [[require_rational(x) for x in row] + [require_rational(target[i])] for i, row in enumerate(matrix)]
    for column in range(n):
        pivot = next((i for i in range(column, n) if rows[i][column]), None)
        if pivot is None:
            raise ValueError("singular system")
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [x / scale for x in rows[column]]
        for i in range(n):
            if i != column:
                scale = rows[i][column]
                rows[i] = [x - scale * y for x, y in zip(rows[i], rows[column], strict=True)]
    return tuple(row[-1] for row in rows)


def fit(summary, action_id):
    m = summary.moments[summary.contract.actions.index(action_id)]
    if m.observed_count == 0:
        return Fit("unlearned_no_observed_outcomes", 0, None)
    matrix, target = normal_equations(summary, action_id)
    return Fit("fit_to_observed_outcomes", m.observed_count, solve(matrix, target))


def data_sse(summary, action_id, weights):
    """Absolute masked SSE, including the indispensable target-energy term."""
    c = summary.contract
    w = vector(weights, c.width)
    m = summary.moments[c.actions.index(action_id)]
    quadratic = sum(w[i] * m.gram[i][j] * w[j] for i in range(c.width) for j in range(c.width))
    return quadratic - 2 * sum(x * y for x, y in zip(w, m.rhs, strict=True)) + m.target_energy


def objective(summary, action_id, weights):
    """Unnormalised SSE plus one ridge penalty around the frozen prior."""
    c = summary.contract
    w = vector(weights, c.width)
    prior = c.prior[c.actions.index(action_id)]
    return data_sse(summary, action_id, w) + c.ridge * sum((x - y) ** 2 for x, y in zip(w, prior, strict=True))
