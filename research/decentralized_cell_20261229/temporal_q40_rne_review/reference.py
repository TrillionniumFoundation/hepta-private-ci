"""Mathematical Q40/RNE prototype only; not an installed Cell kernel."""
from fractions import Fraction

H = 8 * (1 << 24)
F = 1 << 40
STATE_LIMIT = H * F
TAU_MAX = 86_400_000_000
U64_MAX = (1 << 64) - 1
I128_MIN, I128_MAX = -(1 << 127), (1 << 127) - 1

def trunc_zero(n, denominator):
    if denominator <= 0:
        raise ValueError("positive denominator required")
    return -(abs(n) // denominator) if n < 0 else n // denominator

def floor_parts_from_trunc(n, denominator):
    q = trunc_zero(n, denominator)
    r = n - q * denominator
    if r < 0:
        q -= 1
        r += denominator
    assert n == q * denominator + r and 0 <= r < denominator
    return q, r

def rne_ratio(n, denominator):
    q, r = floor_parts_from_trunc(n, denominator)
    return q + int(2 * r > denominator or (2 * r == denominator and q % 2 != 0))

def step_q40(state, drive_q24, tau, dt, details=False):
    values = (state, drive_q24, tau, dt)
    if any(type(v) is not int for v in values):
        raise ValueError("integer inputs required")
    if not -STATE_LIMIT <= state <= STATE_LIMIT:
        raise ValueError("internal state outside closed legal interval")
    if not -H <= drive_q24 <= H:
        raise ValueError("drive outside legal interval")
    if not 1 <= tau <= TAU_MAX or not 1 <= dt <= U64_MAX:
        raise ValueError("clock parameter outside arithmetic domain")
    drive = drive_q24 * F
    denominator = tau + dt
    difference = state - drive
    numerator = tau * difference
    q, remainder = floor_parts_from_trunc(numerator, denominator)
    base = drive + q
    after = base + int(2 * remainder > denominator
                       or (2 * remainder == denominator and base % 2 != 0))
    intermediate = dict(drive=drive, denominator=denominator, difference=difference,
                        numerator=numerator, quotient=q, remainder=remainder,
                        base=base, twice_remainder=2*remainder, after=after)
    assert all(I128_MIN <= x <= I128_MAX for x in intermediate.values())
    assert abs(difference) <= 1 << 68
    assert abs(numerator) < 1 << 105
    assert denominator < 1 << 65 and 2*remainder < 1 << 66
    assert min(state, drive) <= after <= max(state, drive)
    return (after, intermediate) if details else after

def fraction_reference_step(state, drive_q24, tau, dt):
    # Unbounded full numerator, distinct from the bounded rearrangement.
    return round(Fraction(tau*state + dt*(drive_q24*F), tau+dt))

def project_trunc_q24(state):
    return trunc_zero(state, F)

def project_rne_q24(state):
    return rne_ratio(state, F)

def step_v1(state_q24, drive_q24, tau, dt):
    return trunc_zero(tau*state_q24 + dt*drive_q24, tau+dt)

def uniform_error_bound():
    return Fraction(TAU_MAX+1, 2*F)

def fixed_gap_condition(gap, drive_q24, tau, dt):
    twice = 2*dt*abs(gap)
    denominator = tau+dt
    return (twice < denominator
            or (twice == denominator and (drive_q24*F+gap) % 2 == 0))

def constant_gap_bound(initial_gap_q24, tau, dt, steps):
    a = Fraction(tau, tau+dt)
    error = Fraction(tau+dt, 2*F*dt)
    return error+(Fraction(initial_gap_q24)-error)*a**steps
