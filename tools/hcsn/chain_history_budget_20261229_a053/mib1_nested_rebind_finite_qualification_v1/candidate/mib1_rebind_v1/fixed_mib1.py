"""SOURCE_ONLY: Q16 parameter-box / Q30 posterior enclosure, not calibrated.

The fixed parameter box must cover the true fixed generating law before use.
Construction/loads validate representation, not coverage or observation history.
This draft has not been imported or run. It is not the qualified MIQ1 V1 module.
"""
from dataclasses import dataclass
import struct

Q = 1 << 16
M = 1 << 30
MAX_CURSOR = (1 << 32) - 1
MAX_DENOMINATOR = (Q - 1) * Q * M
LAYOUT = struct.Struct("<4sIIIIIII")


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
class MarkovParameterBoxState:
    p_lower_q16: int
    p_upper_q16: int
    h_lower_q16: int
    h_upper_q16: int
    cursor: int
    lower_q30: int
    upper_q30: int

    def __post_init__(self):
        values = (self.p_lower_q16, self.p_upper_q16,
                  self.h_lower_q16, self.h_upper_q16, self.cursor,
                  self.lower_q30, self.upper_q30)
        if not (all(type(x) is int for x in values)
                and 1 <= self.p_lower_q16 <= self.p_upper_q16 < Q
                and 0 <= self.h_lower_q16 <= self.h_upper_q16 <= Q
                and 0 <= self.cursor <= MAX_CURSOR
                and 0 <= self.lower_q30 <= self.upper_q30 <= M):
            raise ValueError("invalid parameter-box interval state")
        if self.cursor == 0 and (self.lower_q30, self.upper_q30) != (M // 2, M // 2):
            raise ValueError("cursor zero requires uniform prior")

    @classmethod
    def initial(cls, p_lower_q16, p_upper_q16, h_lower_q16, h_upper_q16):
        return cls(p_lower_q16, p_upper_q16, h_lower_q16, h_upper_q16,
                   0, M // 2, M // 2)

    def step(self, observation):
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("binary observation required")
        if self.cursor == MAX_CURSOR:
            raise OverflowError("cursor exhausted")
        corners = tuple(h * (M - z) + (Q - h) * z
                        for h in (self.h_lower_q16, self.h_upper_q16)
                        for z in (self.lower_q30, self.upper_q30))
        if observation == 1:
            likelihood_lower = self.p_lower_q16
            likelihood_upper = self.p_upper_q16
        else:
            likelihood_lower = Q - self.p_upper_q16
            likelihood_upper = Q - self.p_lower_q16

        def posterior(t, likelihood):
            yes = likelihood * t
            no = (Q - likelihood) * (Q * M - t)
            return ratio_bounds(yes, yes + no)

        lo = posterior(min(corners), likelihood_lower)[0]
        hi = posterior(max(corners), likelihood_upper)[1]
        return MarkovParameterBoxState(
            self.p_lower_q16, self.p_upper_q16,
            self.h_lower_q16, self.h_upper_q16, self.cursor + 1, lo, hi)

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
        return LAYOUT.pack(
            b"MIB1", self.p_lower_q16, self.p_upper_q16,
            self.h_lower_q16, self.h_upper_q16, self.cursor,
            self.lower_q30, self.upper_q30)

    @classmethod
    def loads(cls, raw):
        if type(raw) is not bytes or len(raw) != LAYOUT.size:
            raise ValueError("exact 32-byte MIB1 state required")
        magic, p_lo, p_hi, h_lo, h_hi, cursor, lo, hi = LAYOUT.unpack(raw)
        if magic != b"MIB1":
            raise ValueError("unknown state version")
        return cls(p_lo, p_hi, h_lo, h_hi, cursor, lo, hi)

