"""Bounded integer prototype; no owner, persistence authority or payment API."""
from dataclasses import dataclass

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
P = 27
M0 = 1 << P
EMIN = -(1 << 62)
Q = B = 1 << 16
READ_BITS = 20
NMAX = ((1 << 62) - P) // 33
BETS = (0, 65536, 32768, 16384, 8192, 4096, 2048, 1024,
        512, 256, 128, 64, 32, 16, 8, 4, 2, 1)


class Refusal(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Work:
    """Counts explicit helpers only; runtime usage measures the complete work."""
    def __init__(self, limit=2000000):
        self.limit = limit
        self.operations = 0
        self.max_abs_intermediate = 0
        self.kind = {}

    def note(self, kind, *values):
        self.operations += 1
        self.kind[kind] = self.kind.get(kind, 0) + 1
        if self.operations > self.limit:
            raise Refusal('work_budget')
        for value in values:
            if type(value) is not int or not I64_MIN <= value <= I64_MAX:
                raise Refusal('i64_intermediate')
            self.max_abs_intermediate = max(self.max_abs_intermediate, abs(value))

    def snapshot(self):
        return {'explicit_operations': self.operations,
                'max_abs_intermediate': self.max_abs_intermediate,
                'kinds': dict(self.kind),
                'scope': 'Explicit integer helpers; excludes Python allocation/IO/hash costs'}


def integer(value, low, high, code):
    if type(value) is not int or not low <= value <= high:
        raise Refusal(code)
    return value


def add(a, b, work):
    value = a + b
    work.note('add', a, b, value)
    return value


def mul(a, b, work):
    value = a * b
    work.note('mul', a, b, value)
    return value


def shift(a, count, work):
    integer(count, 0, 62, 'shift_count')
    value = a << count
    work.note('left_shift', a, count, value)
    return value


def divmod64(a, d, work):
    q, s = divmod(a, d)
    work.note('divmod', a, d, q, s)
    return q, s


@dataclass(frozen=True)
class Wealth:
    m: int
    e: int
    zero: bool = False

    def row(self):
        return {'m': self.m, 'e': self.e, 'zero': self.zero}


ZERO = Wealth(0, 0, True)
INITIAL = Wealth(M0, -P)


def validate_wealth(state):
    if type(state) is not Wealth or type(state.zero) is not bool:
        raise Refusal('wealth_type')
    if state.zero:
        if type(state.m) is not int or type(state.e) is not int or (state.m, state.e) != (0, 0):
            raise Refusal('zero_encoding')
    else:
        integer(state.m, M0, 2 * M0 - 1, 'mantissa')
        integer(state.e, EMIN, I64_MAX, 'exponent')


def normalize(state, a, d, work):
    """Generic rational kernel, broader than score-factor reachability."""
    validate_wealth(state)
    integer(d, 1, 1 << 33, 'denominator')
    integer(a, 0, 2 * d, 'numerator')
    trace = {'before': state.row(), 'a': a, 'd': d, 'scope': 'generic_normalizer'}
    if state.zero or a == 0:
        trace.update({'after': ZERO.row(), 'k': None,
                      'reason': 'zero_input' if state.zero else 'true_zero_factor'})
        return ZERO, trace
    n = mul(state.m, a, work)
    bn, bd = n.bit_length(), d.bit_length()
    work.note('bit_length', bn, bd)
    l = add(bn, -bd, work)
    if l >= 0:
        lhs, rhs = n, shift(d, l, work)
    else:
        lhs, rhs = shift(n, -l, work), d
    work.note('compare', lhs, rhs)
    if lhs < rhs:
        l = add(l, -1, work)
    k = add(l, -P, work)
    integer(k, -33, 1, 'normalizer_shift')
    long_division = []
    if k >= 0:
        mnew, remainder = divmod64(n, shift(d, k, work), work)
    else:
        q, s = divmod64(n, d, work)
        for _ in range(-k):
            v = mul(2, s, work)
            work.note('compare', v, d)
            bit = 1 if v >= d else 0
            s = add(v, -mul(bit, d, work), work)
            q = add(mul(2, q, work), bit, work)
            long_division.append({'q': q, 's': s, 'bit': bit})
        mnew, remainder = q, s
    integer(mnew, M0, 2 * M0 - 1, 'normalized_mantissa')
    enew = add(state.e, k, work)
    integer(enew, EMIN, I64_MAX, 'exponent_floor')
    result = Wealth(mnew, enew)
    trace.update({'n': n, 'bit_lengths': [bn, bd], 'l': l, 'k': k,
                  'long_division': long_division, 'remainder': remainder,
                  'after': result.row()})
    return result, trace


def score_factor(z, r, b, work):
    integer(z, -Q, Q, 'score')
    integer(r, 0, Q, 'gain')
    integer(b, 0, B, 'bet')
    delta = add(z, -r, work)
    d = mul(B, add(Q, r, work), work)
    a = add(d, mul(b, delta, work), work)
    integer(a, 0, 2 * d, 'factor_range')
    return a, d


def readout(state, work):
    validate_wealth(state)
    if state.zero:
        return 0
    integer(state.e, EMIN, -6, 'readout_exponent')
    s = add(state.e, READ_BITS, work)
    if s >= 0:
        integer(s, 0, 14, 'readout_shift')
        return shift(state.m, s, work)
    if s <= -(P + 1):
        return 0
    integer(-s, 1, P, 'readout_shift')
    value = state.m >> (-s)
    work.note('right_shift', state.m, -s, value)
    return value


def threshold(trial, work):
    integer(trial, 1, 64, 'trial')
    return mul(360, mul(trial, add(trial, 1, work), work), work)


def mixture_readout(states, trial, work):
    if type(states) is not tuple or len(states) != 18:
        raise Refusal('mixture_shape')
    a = threshold(trial, work)
    values = tuple(readout(state, work) for state in states)
    total = 0
    for value in values:
        total = add(total, value, work)
        if total >= 1 << 42:
            raise Refusal('mixture_bound')
    target = shift(a, READ_BITS, work)
    work.note('compare', total, target)
    return {'values': list(values), 'total': total, 'threshold': target,
            'threshold_reached': total >= target,
            'scope': 'Numerical readout only, not source/owner authority'}


def budget_can_update(n, limit):
    integer(limit, 1, NMAX, 'step_limit')
    integer(n, 0, limit, 'step_count')
    return n < limit


class Candidate:
    """Ephemeral initialized stream; no persistence/load/authentication API."""
    __slots__ = ('trial', 'gain', 'limit', 'n', 'states', 'status', 'work', '_binding')

    def __init__(self, trial, gain, limit, work):
        integer(trial, 1, 64, 'trial')
        integer(gain, 0, Q, 'gain')
        budget_can_update(0, limit)
        self.trial, self.gain, self.limit, self.work = trial, gain, limit, work
        self._binding = (trial, gain, limit)
        self.n = 0
        self.states = (INITIAL,) * 18
        self.status = 'active'

    def update(self, z, sequence):
        if self.status != 'active':
            raise Refusal('stopped')
        try:
            if (self.trial, self.gain, self.limit) != self._binding:
                raise Refusal('context_changed')
            integer(sequence, 1, NMAX, 'sequence')
            if sequence != self.n + 1:
                raise Refusal('sequence')
            if not budget_can_update(self.n, self.limit):
                self.status = 'budget_exhausted'
                raise Refusal('step_budget')
            if type(self.states) is not tuple or len(self.states) != 18:
                raise Refusal('mixture_shape')
            factors = tuple(score_factor(z, self.gain, b, self.work) for b in BETS)
            next_states, traces = [], []
            for state, (a, d) in zip(self.states, factors):
                result, trace = normalize(state, a, d, self.work)
                if trace['k'] is not None and trace['k'] < -17:
                    raise Refusal('score_unreachable_shift')
                next_states.append(result)
                traces.append({'a': a, 'd': d, 'k': trace['k'], 'after': result.row()})
            states = tuple(next_states)
            read = mixture_readout(states, self.trial, self.work)
            n = add(self.n, 1, self.work)
            status = ('accepted' if read['threshold_reached'] else
                      'budget_exhausted' if n == self.limit else 'active')
        except Refusal:
            if self.status != 'budget_exhausted':
                self.status = 'invalid'
            raise
        self.states, self.n, self.status = states, n, status
        return {'n': n, 'score': z, 'states': traces, 'readout': read, 'status': status}
