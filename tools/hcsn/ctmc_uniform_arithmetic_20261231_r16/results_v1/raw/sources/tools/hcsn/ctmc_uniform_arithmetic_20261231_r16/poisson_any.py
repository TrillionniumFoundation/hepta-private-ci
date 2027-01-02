"""R5 outward Poisson construction extended to exact rational active time.

This module creates no tables at import. A caller supplies a bounded budget and
a mutable record so every completed coefficient survives an ordinary exception.
"""
from fractions import Fraction as F
import math
from tools.hcsn.state_generator_20261230_r5 import arithmetic as A

MAX_TIME_BITS = 1084
MAX_QUERY_TIME_BITS = 1080


def admit_time(grid, duration):
    A.require(type(grid) is str and grid in A.GRID_DATA, "Frozen grid")
    A.require(type(duration) is F, "Explicit Fraction active time required")
    A.require(0 <= duration <= F(6, 5), "Active time in the closed fixed window")
    A.require(duration.numerator.bit_length() <= MAX_TIME_BITS
              and duration.denominator.bit_length() <= MAX_TIME_BITS,
              "Bounded exact time representation")


def poisson_table(grid, duration, budget, record):
    """Return the original R5 table ABI at an admitted rational time."""
    admit_time(grid, duration)
    A.require(isinstance(record, dict), "Owned coefficient record")
    settings = A.GRID_DATA[grid]
    delta, degree = settings["delta"], settings["K"]
    nu = 2 * A.D / delta**2
    z = nu * duration
    record.update(status="started", grid=grid, duration=duration, nu=nu, z=z,
                  K=degree, weights_completed=0, weights=[],
                  denominator=str(A.POISSON_DEN),
                  arbitrary_rational_active_time=True,
                  exp_seed_attempted=False, exp_seed_completed=False)
    with budget.scope("weight_table", grid=grid, duration=str(duration)):
        if duration == 0:
            weights = (1.0,) + (0.0,) * degree
            rational = (F(1),) + (F(0),) * degree
            for j, (value, exact) in enumerate(zip(weights, rational)):
                integer = A.POISSON_DEN if j == 0 else 0
                record["weights"].append({
                    "j": j, "low_count": str(integer), "high_count": str(integer),
                    "float_hex": value.hex(), "stored_exact": exact,
                    "coefficient_error": F(0), "conversion_error": F(0)})
                record["weights_completed"] = j + 1
            record.update(status="completed", exact_zero_time=True,
                          next_weight_counts=("0", "0"), tail_upper=F(0),
                          coefficient_l1_error=F(0), stored_weight_mass=F(1),
                          prefix_mass_interval=(F(1), F(1)),
                          zero_binary64_weights=degree, exponent_evaluations=0,
                          gaussian_evaluations=0)
            return dict(grid=grid, duration=duration, nu=nu, z=z, K=degree,
                        weights=weights, rational_weights=rational,
                        tail=F(0), epsilon=F(0), mass=F(1))
        record["exp_seed_attempted"] = True
        low, high = A.exp_negative_interval(z, budget)
        record["exp_seed_completed"] = True
        weights, rational_weights = [], []
        epsilon, mass = F(0), F(0)
        prefix_low, prefix_high = 0, 0
        for j in range(degree + 2):
            if j:
                budget.tick("poisson_update")
                denominator = z.denominator * j
                low = low * z.numerator // denominator
                high = A.ceil_ratio(high * z.numerator, denominator)
                high = min(A.POISSON_DEN, high)
            A.require(0 <= low <= high <= A.POISSON_DEN, "Poisson enclosure")
            if j == degree + 1:
                record["next_weight_counts"] = (str(low), str(high))
                next_upper = F(high, A.POISSON_DEN)
                break
            midpoint = F(low + high, 2 * A.POISSON_DEN)
            value = float(midpoint)
            A.require(math.isfinite(value) and 0 <= value <= 1,
                      "Stored nonnegative binary64 Poisson weight")
            exact = A.dyadic(value)
            conversion = abs(exact - midpoint)
            A.require(conversion <= A.UNIT * midpoint + A.TINY,
                      "Actual nearest-rounding conversion envelope")
            error = max(abs(exact - F(low, A.POISSON_DEN)),
                        abs(exact - F(high, A.POISSON_DEN)))
            epsilon += error
            mass += exact
            prefix_low += low
            prefix_high += high
            weights.append(value)
            rational_weights.append(exact)
            record["weights"].append({
                "j": j, "low_count": str(low), "high_count": str(high),
                "float_hex": value.hex(), "stored_exact": exact,
                "coefficient_error": error, "conversion_error": conversion})
            record["weights_completed"] = j + 1
        A.require(z < degree + 2, "Geometric Poisson tail ratio")
        tail = next_upper / (1 - z / F(degree + 2))
        A.require(F(prefix_low, A.POISSON_DEN) <= 1
                  <= F(prefix_high, A.POISSON_DEN) + tail,
                  "Poisson mass enclosed")
        A.require(tail <= F(1, 10**20), "Unchanged finite tail gate")
        record.update(
            status="completed", exact_zero_time=False, tail_upper=tail,
            coefficient_l1_error=epsilon, stored_weight_mass=mass,
            prefix_mass_interval=(F(prefix_low, A.POISSON_DEN),
                                  F(prefix_high, A.POISSON_DEN)),
            zero_binary64_weights=sum(x == 0.0 for x in weights),
            exponent_evaluations=0, gaussian_evaluations=0,
            probability_interpretation=(
                "Point query of the exact CTMC, with uniform finite-window "
                "arithmetic bounds supplied by the separate R16 theorem"))
        return dict(grid=grid, duration=duration, nu=nu, z=z, K=degree,
                    weights=tuple(weights), rational_weights=tuple(rational_weights),
                    tail=tail, epsilon=epsilon, mass=mass)


def active_times(duration):
    """At most twelve positive exact times for the two fixed count channels."""
    admit_time("coarse", duration)
    A.require(duration.numerator.bit_length() <= MAX_QUERY_TIME_BITS
              and duration.denominator.bit_length() <= MAX_QUERY_TIME_BITS,
              "Four spare bits for exact fixed-delay subtraction")
    times = set()
    for delay in (F(0), F(1, 10)):
        for n in range(6):
            active = duration - delay - n * A.H
            if active > 0:
                times.add(active)
    A.require(len(times) <= 12, "Fixed six-hit two-delay time union")
    return tuple(sorted(times))


def prepare_count_tables(grid, duration, budget, records):
    """Prepare the dictionary consumed by the unchanged R5 cumulative method.

    The caller's existing Cascade must already have its validated stored matrix
    and powers. This function does not build a generator or a power sequence.
    Query time has at most 1080 numerator/denominator bits; derived active
    times fit the direct-table limit of 1084 bits. Every nonnegative binary64
    time in the window is included. Zero duration returns an empty dictionary.
    """
    admit_time(grid, duration)
    A.require(isinstance(records, list), "Owned table records")
    tables = {}
    for active in active_times(duration):
        row = {}
        records.append(row)
        tables[(grid, active)] = poisson_table(grid, active, budget, row)
    return tables
