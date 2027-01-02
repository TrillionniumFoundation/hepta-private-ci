"""Bounded exact optimal stopping on one rational posterior-odds orbit."""

from dataclasses import dataclass
from fractions import Fraction

from .field import integer, rational


class ConstructionBudgetExceeded(ValueError):
    """No approximate or truncated head is returned after a budget failure."""

    def __init__(self, limit):
        self.limit = limit
        super().__init__(f"exact construction exceeds {limit}")


@dataclass(frozen=True)
class ConstructionLimits:
    max_interior_states: int = 64
    max_abs_index: int = 256
    max_discovery_steps: int = 512
    max_policy_evaluations: int = 65
    max_rational_bits: int = 8192
    max_operations: int = 200_000

    def __post_init__(self):
        integer(self.max_interior_states, 0, 64)
        integer(self.max_abs_index, 0, 256)
        integer(self.max_discovery_steps, 1, 512)
        integer(self.max_policy_evaluations, 1, 65)
        integer(self.max_rational_bits, 64, 8192)
        integer(self.max_operations, 1, 200_000)


class Exact:
    """Count rational API operations; this is not a bit-operation cost model."""

    def __init__(self, limits):
        self.limits = limits
        self.operations = 0
        self.largest_rational_bits = 0

    def begin(self):
        if self.operations >= self.limits.max_operations:
            raise ConstructionBudgetExceeded("max_operations")
        self.operations += 1

    def checked(self, value):
        value = Fraction(value)
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > self.limits.max_rational_bits:
            raise ConstructionBudgetExceeded("max_rational_bits")
        self.largest_rational_bits = max(self.largest_rational_bits, bits)
        return value

    def add(self, left, right):
        self.begin()
        return self.checked(left + right)

    def sub(self, left, right):
        self.begin()
        return self.checked(left - right)

    def mul(self, left, right):
        self.begin()
        return self.checked(left * right)

    def div(self, left, right):
        self.begin()
        return self.checked(Fraction(left) / right)

    def power(self, value, exponent):
        integer(exponent, -257, 257)
        self.begin()
        return self.checked(value ** exponent)


@dataclass(frozen=True)
class OrbitSolution:
    prior: Fraction
    accuracy: Fraction
    cost: Fraction
    indices: tuple
    interior: tuple
    outer_bounds: tuple | None
    beliefs: tuple
    positive_probabilities: tuple
    weights: tuple
    values: tuple
    expected_steps: tuple
    success_probabilities: tuple
    actions: tuple
    children: tuple
    initial_state: int
    policy_evaluations: int
    improvement_additions: tuple
    discovery_steps: int
    rational_operations: int
    largest_rational_bits: int


class OrbitCompiler:
    def __init__(self, prior, accuracy, cost, limits):
        if type(limits) is not ConstructionLimits:
            raise ValueError("validated ConstructionLimits required")
        self.b, self.p, self.c = map(rational, (prior, accuracy, cost))
        if not 0 <= self.b <= 1 or not Fraction(1, 2) < self.p < 1 or self.c <= 0:
            raise ValueError("prior in [0,1], accuracy in (1/2,1), and cost > 0 required")
        self.limits, self.e = limits, Exact(limits)
        for value in (self.b, self.p, self.c):
            self.e.checked(value)
        self.cache = {0: self.b}
        self.probabilities = {}
        self.discovery_steps = 0
        self.odds = None if self.b in (0, 1) else self.e.div(self.b, self.e.sub(1, self.b))
        self.multiplier = self.e.div(self.p, self.e.sub(1, self.p))
        self.drift = self.e.sub(self.e.mul(2, self.p), 1)

    def posterior(self, index):
        integer(index, -self.limits.max_abs_index - 1, self.limits.max_abs_index + 1)
        if index not in self.cache:
            if self.odds is None:
                self.cache[index] = self.b
            else:
                odds = self.e.mul(self.odds, self.e.power(self.multiplier, index))
                self.cache[index] = self.e.div(odds, self.e.add(1, odds))
        return self.cache[index]

    def terminal(self, index):
        belief = self.posterior(index)
        return max(belief, self.e.sub(1, belief))

    def positive(self, index):
        if index not in self.probabilities:
            self.probabilities[index] = self.e.add(
                self.e.sub(1, self.p), self.e.mul(self.drift, self.posterior(index)))
        return self.probabilities[index]

    def visit(self, index, odds):
        if abs(index) > self.limits.max_abs_index:
            raise ConstructionBudgetExceeded("max_abs_index")
        if self.discovery_steps >= self.limits.max_discovery_steps:
            raise ConstructionBudgetExceeded("max_discovery_steps")
        self.discovery_steps += 1
        self.cache[index] = self.e.div(odds, self.e.add(1, odds))
        return index, odds

    def discover(self):
        if self.c >= Fraction(1, 2) or self.odds is None:
            return (), None
        low = self.e.div(self.c, self.e.sub(1, self.c))
        high = self.e.div(1, low)
        index, odds = 0, self.odds
        if odds > low:
            while odds > low:
                index, odds = self.visit(index - 1, self.e.div(odds, self.multiplier))
        else:
            while True:
                following = self.e.mul(odds, self.multiplier)
                if following > low:
                    break
                index, odds = self.visit(index + 1, following)
        lower, interior = index, []
        while True:
            index, odds = self.visit(index + 1, self.e.mul(odds, self.multiplier))
            if odds >= high:
                return tuple(interior), (lower, index)
            if len(interior) >= self.limits.max_interior_states:
                raise ConstructionBudgetExceeded("max_interior_states")
            interior.append(index)

    def evaluate(self, interior, observing, steps=False):
        """Exact tridiagonal solves on disjoint continue blocks."""
        e = self.e
        values = {k: Fraction(0) if steps else self.terminal(k) for k in interior}
        position = 0
        while position < len(interior):
            if interior[position] not in observing:
                position += 1
                continue
            end = position
            while end + 1 < len(interior) and interior[end + 1] in observing:
                end += 1
            upper, rhs = [], []
            for offset in range(position, end + 1):
                index = interior[offset]
                a, b = self.positive(index), e.sub(1, self.positive(index))
                left = -b if offset > position else Fraction(0)
                right = -a if offset < end else Fraction(0)
                target = Fraction(1) if steps else -self.c
                if not steps and offset == position:
                    target = e.add(target, e.mul(b, self.terminal(index - 1)))
                if not steps and offset == end:
                    target = e.add(target, e.mul(a, self.terminal(index + 1)))
                pivot = e.sub(1, e.mul(left, upper[-1] if upper else Fraction(0)))
                if pivot <= 0:
                    raise ArithmeticError("proper-policy tridiagonal pivot is not positive")
                target = e.sub(target, e.mul(left, rhs[-1] if rhs else Fraction(0)))
                upper.append(e.div(right, pivot))
                rhs.append(e.div(target, pivot))
            following = Fraction(0)
            for offset in range(end, position - 1, -1):
                local = offset - position
                following = e.sub(rhs[local], e.mul(upper[local], following))
                values[interior[offset]] = following
            position = end + 1
        return values

    def observe_value(self, index, values):
        e = self.e
        left = values[index - 1] if index - 1 in values else self.terminal(index - 1)
        right = values[index + 1] if index + 1 in values else self.terminal(index + 1)
        a = self.positive(index)
        return e.add(-self.c, e.add(e.mul(e.sub(1, a), left), e.mul(a, right)))

    def solve(self):
        interior, bounds = self.discover()
        observing, values, additions, evaluations = frozenset(), {}, [], 0
        if interior:
            while True:
                if evaluations >= self.limits.max_policy_evaluations:
                    raise ConstructionBudgetExceeded("max_policy_evaluations")
                evaluations += 1
                values = self.evaluate(interior, observing)
                if any(not self.terminal(k) <= values[k] <= 1 for k in interior):
                    raise ArithmeticError("monotone-policy value invariant failed")
                updated = frozenset(k for k in interior
                                    if self.observe_value(k, values) > self.terminal(k))
                if not observing <= updated:
                    raise ArithmeticError("continue set decreased from an all-stop start")
                if updated == observing:
                    break
                additions.append(tuple(sorted(updated - observing)))
                observing = updated
            if evaluations > len(interior) + 1:
                raise ArithmeticError("monotone policy evaluation bound failed")
        expected = self.evaluate(interior, observing, steps=True) if interior else {}
        indices = tuple(sorted({0, *interior, *(bounds or ())}))
        rows, beliefs, probabilities, final_values, times, successes, actions, children = (
            [], [], [], [], [], [], [], [])
        locations = {k: i for i, k in enumerate(indices)}
        for index in indices:
            belief = self.posterior(index)
            row = (belief, self.e.sub(1, belief), self.observe_value(index, values))
            action = max(range(3), key=lambda a: row[a])
            value = values[index] if index in values else self.terminal(index)
            time = expected.get(index, Fraction(0))
            success = self.e.add(value, self.e.mul(self.c, time))
            if max(row) != value or not 0 <= success <= 1 or time < 0:
                raise ArithmeticError("materialized head violates Bellman or cost identity")
            if (action == 2) != (index in observing) or (action != 2 and time != 0):
                raise ArithmeticError("materialized action or stopping time differs from policy")
            rows.append(row)
            beliefs.append(belief)
            probabilities.append(self.positive(index))
            final_values.append(value)
            times.append(time)
            successes.append(success)
            actions.append(action)
            children.append((locations[index - 1], locations[index + 1]) if action == 2 else None)
        return OrbitSolution(self.b, self.p, self.c, indices, interior, bounds,
            tuple(beliefs), tuple(probabilities), tuple(rows), tuple(final_values),
            tuple(times), tuple(successes), tuple(actions), tuple(children), locations[0],
            evaluations, tuple(additions), self.discovery_steps, self.e.operations,
            self.e.largest_rational_bits)


def compile_arbitrary_prior(prior, accuracy, cost, limits=ConstructionLimits()):
    return OrbitCompiler(prior, accuracy, cost, limits).solve()
