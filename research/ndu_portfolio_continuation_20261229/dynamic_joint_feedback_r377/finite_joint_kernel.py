"""Source-only finite joint-generation kernel. No sampling or model imports."""
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product

def rational(value):
    if type(value) not in (int, Q):
        raise TypeError("exact int/Fraction input required")
    value = Q(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 256:
        raise ValueError("input rational bit cap")
    return value

@dataclass(frozen=True, order=True)
class State:
    context: int
    progress: tuple
    budget: int
    remaining: int

@dataclass(frozen=True)
class Atom:
    event: tuple
    probability: Q
    next_state: State
    utility_cost: Q
    physical_charge: int

@dataclass(frozen=True)
class Kernel:
    """Frozen reference model, not a fitted neural decoder.
    weights[context][h], base/rate[context][h][modality].
    charge[h][bits], fee[h][bits], fee_rate[h][bits][modality].
    Fresh latent each step; physical charge never depends continuously on action.
    """
    maxima: tuple
    budget_cap: int
    horizon: int
    weights: tuple
    base: tuple
    rate: tuple
    charge: tuple
    fee: tuple
    fee_rate: tuple

    @property
    def modalities(self):
        return len(self.maxima)

    @property
    def events(self):
        return tuple(product((0, 1), repeat=self.modalities))

    def validate(self):
        def exact_tree(value):
            if isinstance(value, tuple):
                for item in value:
                    exact_tree(item)
            elif type(value) not in (int, Q):
                raise TypeError("tables require exact int/Fraction tuples")
            elif max(Q(value).numerator.bit_length(), Q(value).denominator.bit_length()) > 256:
                raise ValueError("input rational bit cap")
        for table in (self.weights, self.base, self.rate, self.charge, self.fee, self.fee_rate):
            exact_tree(table)
        if type(self.maxima) is not tuple:
            raise TypeError("immutable maxima tuple required")
        m = self.modalities
        if not 1 <= m <= 4 or not 1 <= len(self.weights) <= 16:
            raise ValueError("bounded dimensions")
        if not all(type(x) is int and 1 <= x <= 16 for x in self.maxima):
            raise ValueError("progress range")
        if type(self.budget_cap) is not int or not 0 <= self.budget_cap <= 64:
            raise ValueError("budget cap")
        if type(self.horizon) is not int or not 0 <= self.horizon <= 16:
            raise ValueError("horizon")
        state_count = len(self.weights)*(self.budget_cap+1)*(self.horizon+1)
        for size in self.maxima:
            state_count *= size+1
        if state_count > 4096:
            raise ValueError("complete state table exceeds fixed cap")
        latent = len(self.weights[0])
        if not 1 <= latent <= 2:
            raise ValueError("latent cap")
        if len(self.base) != len(self.weights) or len(self.rate) != len(self.weights):
            raise ValueError("context shape")
        for z, weights in enumerate(self.weights):
            if len(weights) != latent or min(weights) < 0 or sum(weights, Q(0)) != 1:
                raise ValueError("latent law")
            if len(self.base[z]) != latent or len(self.rate[z]) != latent:
                raise ValueError("latent shape")
            for h in range(latent):
                if len(self.base[z][h]) != m or len(self.rate[z][h]) != m:
                    raise ValueError("modality shape")
                for b, v in zip(self.base[z][h], self.rate[z][h]):
                    if not (0 <= b <= 1 and 0 <= b+v <= 1):
                        raise ValueError("affine probability over full simplex")
        if not all(len(rows) == latent for rows in (self.charge, self.fee, self.fee_rate)):
            raise ValueError("event tables")
        for h in range(latent):
            if not all(len(rows[h]) == 2**m for rows in (self.charge, self.fee, self.fee_rate)):
                raise ValueError("complete event table")
            for j in range(2**m):
                d = self.charge[h][j]
                if type(d) is not int or not 0 <= d <= self.budget_cap:
                    raise ValueError("integer physical charge")
                rates = self.fee_rate[h][j]
                if len(rates) != m or any(self.fee[h][j]+x < 0 for x in rates):
                    raise ValueError("nonnegative fee on full simplex")
        return self

    def states(self):
        for z in range(len(self.weights)):
            for k in product(*(range(v+1) for v in self.maxima)):
                for b in range(self.budget_cap+1):
                    for n in range(self.horizon+1):
                        yield State(z, k, b, n)

    def max_charge(self):
        return max(d for row in self.charge for d in row)

    def can_continue(self, state):
        return state.remaining > 0 and state.budget >= self.max_charge()

    def validate_state(self, state):
        if not isinstance(state, State) or type(state.context) is not int or not 0 <= state.context < len(self.weights):
            raise ValueError("state context")
        if type(state.progress) is not tuple or len(state.progress) != self.modalities or any(
            type(x) is not int or not 0 <= x <= limit
            for x, limit in zip(state.progress, self.maxima)):
            raise ValueError("state progress")
        if type(state.budget) is not int or not 0 <= state.budget <= self.budget_cap:
            raise ValueError("state budget")
        if type(state.remaining) is not int or not 0 <= state.remaining <= self.horizon:
            raise ValueError("state clock")

    def atoms(self, state, allocation):
        self.validate_state(state)
        if not self.can_continue(state):
            raise ValueError("forced STOP; no continuation kernel")
        a = tuple(rational(x) for x in allocation)
        if len(a) != self.modalities or min(a) < 0 or sum(a, Q(0)) != 1:
            raise ValueError("simplex allocation")
        result = []
        for h, w in enumerate(self.weights[state.context]):
            u = tuple(Q(0) if state.progress[i] == self.maxima[i] else
                      self.base[state.context][h][i]+self.rate[state.context][h][i]*a[i]
                      for i in range(self.modalities))
            for j, bits in enumerate(self.events):
                p = w
                for bit, success in zip(bits, u):
                    p *= success if bit else 1-success
                if p == 0:
                    continue
                d = self.charge[h][j]
                nxt = State(state.context,
                    tuple(min(k+bit, limit) for k, bit, limit in
                          zip(state.progress, bits, self.maxima)),
                    state.budget-d, state.remaining-1)
                self.validate_state(nxt)
                fee = self.fee[h][j]+sum((v*x for v, x in zip(self.fee_rate[h][j], a)), Q(0))
                result.append(Atom((h, bits), p, nxt, fee, d))
        if not result or sum((r.probability for r in result), Q(0)) != 1:
            raise ArithmeticError("complete joint law normalization")
        return tuple(result)

    def action_constants(self):
        lp = max(sum((w*abs(self.rate[z][h][m]) for h, w in enumerate(weights)), Q(0))
                 for z, weights in enumerate(self.weights) for m in range(self.modalities))
        lc = max(abs(x) for row in self.fee_rate for event in row for x in event)
        cmax = max(self.fee[h][j]+max(self.fee_rate[h][j])
                   for h in range(len(self.charge)) for j in range(2**self.modalities))
        return {"law_tv_l1": lp, "fee_l1": lc, "fee_max": cmax}

def simplex_grid(modalities, denominator):
    if type(modalities) is not int or not 1 <= modalities <= 4:
        raise ValueError("modality count")
    if type(denominator) is not int or not 1 <= denominator <= 64:
        raise ValueError("fixed grid cap")
    count = 1
    for i in range(1, modalities):
        count = count*(denominator+i)//i
    if count > 4096:
        raise ValueError("complete action grid exceeds fixed cap")
    def walk(left, count, prefix):
        if count == 1:
            yield tuple(Q(v, denominator) for v in (*prefix, left))
        else:
            for value in range(left+1):
                yield from walk(left-value, count-1, (*prefix, value))
    return tuple(walk(denominator, modalities, ()))
