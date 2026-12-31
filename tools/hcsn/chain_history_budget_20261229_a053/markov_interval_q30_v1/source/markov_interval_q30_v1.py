"""Outward-rounded binary Markov filter, fixed Q16 parameters, Python reference."""
from dataclasses import dataclass
import struct

Q = 1 << 16
M = 1 << 30
MAX_CURSOR = (1 << 32) - 1
MAX_DENOMINATOR = (Q - 1) * Q * M
LAYOUT = struct.Struct("<4sIIIII")


def ratio_bounds(numerator, denominator):
    """floor/ceil(M*A/D), without forming the wider M*A intermediate."""
    if not (type(numerator) is int and type(denominator) is int
            and 0 <= numerator <= denominator <= MAX_DENOMINATOR
            and denominator > 0):
        raise ValueError("bounded nonnegative ratio required")
    if numerator == denominator:
        return M, M
    quotient, remainder = 0, numerator
    for _ in range(30):
        remainder += remainder
        quotient += quotient
        if remainder >= denominator:
            remainder -= denominator
            quotient += 1
    return quotient, quotient + (remainder != 0)


@dataclass(frozen=True, slots=True)
class MarkovIntervalState:
    p_q16: int
    h_q16: int
    cursor: int
    lower_q30: int
    upper_q30: int

    def __post_init__(self):
        values = (self.p_q16, self.h_q16, self.cursor,
                  self.lower_q30, self.upper_q30)
        if not (all(type(x) is int for x in values)
                and 1 <= self.p_q16 < Q and 0 <= self.h_q16 <= Q
                and 0 <= self.cursor <= MAX_CURSOR
                and 0 <= self.lower_q30 <= self.upper_q30 <= M):
            raise ValueError("invalid fixed-parameter interval state")
        if self.cursor == 0 and (self.lower_q30, self.upper_q30) != (M // 2, M // 2):
            raise ValueError("cursor zero requires uniform prior")

    @classmethod
    def initial(cls, p_q16, h_q16):
        return cls(p_q16, h_q16, 0, M // 2, M // 2)

    def step(self, observation):
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("binary observation required")
        if self.cursor == MAX_CURSOR:
            raise OverflowError("cursor exhausted")
        h = self.h_q16
        predicted = tuple(h * (M - z) + (Q - h) * z
                          for z in (self.lower_q30, self.upper_q30))
        likelihood = self.p_q16 if observation == 1 else Q - self.p_q16

        def posterior(t):
            yes = likelihood * t
            no = (Q - likelihood) * (Q * M - t)
            return ratio_bounds(yes, yes + no)

        lo = posterior(min(predicted))[0]
        hi = posterior(max(predicted))[1]
        return MarkovIntervalState(self.p_q16, h, self.cursor + 1, lo, hi)

    def decision(self):
        if self.lower_q30 > M // 2:
            return 1
        if self.upper_q30 <= M // 2:
            return -1
        return 0

    def choose_or_keep(self, baseline):
        if type(baseline) is not int or baseline not in (-1, 1):
            raise ValueError("binary baseline required")
        return self.decision() or baseline

    def dumps(self):
        return LAYOUT.pack(b"MIQ1", self.p_q16, self.h_q16, self.cursor,
                           self.lower_q30, self.upper_q30)

    @classmethod
    def loads(cls, raw):
        if type(raw) is not bytes or len(raw) != LAYOUT.size:
            raise ValueError("exact 24-byte MIQ1 state required")
        magic, p, h, cursor, lo, hi = LAYOUT.unpack(raw)
        if magic != b"MIQ1":
            raise ValueError("unknown state version")
        return cls(p, h, cursor, lo, hi)
