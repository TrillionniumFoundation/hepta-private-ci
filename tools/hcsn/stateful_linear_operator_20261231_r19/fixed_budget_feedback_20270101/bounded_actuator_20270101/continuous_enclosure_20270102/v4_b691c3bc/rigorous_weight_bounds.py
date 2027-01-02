"""Outward rational bounds for bounded-drift residual transport.
The caller must supply complete cell/error coverage and the true amplitude U.
Outputs are rational; ordinary floating-point rounding is not used internally.
"""
from fractions import Fraction
from functools import lru_cache
from exact_cell_bounds import rational


def _precision(digits):
    if type(digits) is not int or not 16 <= digits <= 100:
        raise ValueError("integer outward precision in [16,100] required")
    return 10**digits


def _floor(value):
    return value.numerator//value.denominator


def _ceil(value):
    return -((-value.numerator)//value.denominator)


def _root_floor(integer, degree):
    if not integer:
        return 0
    low, high = 0, 1 << ((integer.bit_length()+degree-1)//degree)
    while low+1 < high:
        middle = (low+high)//2
        if middle**degree <= integer:
            low = middle
        else:
            high = middle
    return low


def root_interval(value, degree=2, digits=60):
    value = rational(value)
    scale = _precision(digits)
    if value < 0 or type(degree) is not int or not 1 <= degree <= 16:
        raise ValueError("nonnegative radicand and bounded integer root required")
    if not value:
        return Fraction(0), Fraction(0)
    scaled = value*scale**degree
    low_integer, high_integer = _floor(scaled), _ceil(scaled)
    low = _root_floor(low_integer, degree)
    high = _root_floor(high_integer, degree)
    if high**degree < high_integer:
        high += 1
    return Fraction(low, scale), Fraction(high, scale)


@lru_cache(maxsize=128)
def exp_interval(value, digits=60):
    value = rational(value)
    scale = _precision(digits)
    if abs(value) > 1024:
        raise ValueError("exponential argument exceeds declared rational work budget")
    if not value:
        return Fraction(1), Fraction(1)
    a, squarings = abs(value), 0
    while a > 1:
        a /= 2
        squarings += 1
    term = total = Fraction(1)
    n = 0
    tolerance = Fraction(1, scale)
    while True:
        following = term*a/(n+1)
        remainder = following/(1-a/Fraction(n+2))
        if remainder <= tolerance:
            lower = Fraction(_floor(total*scale), scale)
            upper = Fraction(_ceil((total+remainder)*scale), scale)
            break
        total += following
        term = following
        n += 1
        if n > 1000:
            raise ArithmeticError("Taylor bound work budget exhausted")
    for _ in range(squarings):
        lower = Fraction(_floor(lower*lower*scale), scale)
        upper = Fraction(_ceil(upper*upper*scale), scale)
    return (1/upper, 1/lower) if value < 0 else (lower, upper)


def _atan_interval(x, digits):
    tolerance = Fraction(1, 10**digits)
    power = x
    total = Fraction(0)
    n, sign = 0, 1
    while True:
        total += sign*power/(2*n+1)
        power *= x*x
        next_term = power/(2*n+3)
        if next_term <= tolerance:
            other = total-sign*next_term
            return min(total, other), max(total, other)
        n, sign = n+1, -sign


@lru_cache(maxsize=8)
def pi_interval(digits=60):
    _precision(digits)
    a, b = _atan_interval(Fraction(1, 5), digits), _atan_interval(Fraction(1, 239), digits)
    return 16*a[0]-4*b[1], 16*a[1]-4*b[0]


def decay_upper(nonnegative, digits=60):
    value = rational(nonnegative)
    if value < 0:
        raise ValueError("nonnegative decay exponent required")
    if value <= 1024:
        return exp_interval(-value, digits)[1]
    # log(1+z/n)<=z/n gives a strictly positive algebraic upper tail.
    return 1/(1+value/64)**64


def kernel_density_upper(time_low, time_high, space_low, space_high, *,
                         start, beta, diffusion, digits=60):
    """Upper bound for passive half-line killed density over a rectangle.
    None denotes a coarse density supremum containing a t=0 singularity.
    """
    t0, t1, a, b, x, beta, diffusion = map(
        rational, (time_low, time_high, space_low, space_high, start, beta, diffusion))
    if t0 < 0 or t1 < t0 or t1 <= 0 or a < 0 or b <= a or x <= 0 or diffusion <= 0:
        raise ValueError("admitted positive-time/half-line rectangle required")
    drift_low, drift_high = min(beta*t0, beta*t1), max(beta*t0, beta*t1)
    difference_low, difference_high = a-x+drift_low, b-x+drift_high
    distance = (Fraction(0) if difference_low <= 0 <= difference_high
                else min(abs(difference_low), abs(difference_high)))
    if not distance and not t0:
        return None
    critical = distance**2/(2*diffusion)
    peak_time = min(t1, max(t0, critical)) if distance else t0
    pi_lower = pi_interval(digits)[0]
    squared_denominator = 4*pi_lower*diffusion*peak_time
    denominator_lower = max(root_interval(squared_denominator, 2, digits)[0],
                            min(squared_denominator, Fraction(1)))
    numerator_upper = decay_upper(distance**2/(4*diffusion*peak_time), digits)
    killed_factor = min(Fraction(1), x*b/(diffusion*t0)) if t0 else Fraction(1)
    return numerator_upper*killed_factor/denominator_lower


def occupation_mass_upper(time_low, time_high, space_low, space_high, **parameters):
    t0, t1, a, b = map(rational, (time_low, time_high, space_low, space_high))
    if t0 < 0 or t1 < t0 or a < 0 or b <= a:
        raise ValueError("ordered nonnegative rectangle required")
    if t0 == t1:
        return Fraction(0)
    density = kernel_density_upper(t0, t1, a, b, **parameters)
    value = (t1-t0 if density is None else
             min(t1-t0, (t1-t0)*(b-a)*density))
    return min(t1-t0, outward_upper(value, parameters.get("digits", 60)))


def state_mass_upper(time, space_low, space_high, **parameters):
    t, a, b = map(rational, (time, space_low, space_high))
    if t < 0 or a < 0 or b <= a:
        raise ValueError("admitted nonnegative state interval required")
    x = rational(parameters["start"])
    if not t:
        return Fraction(int(a <= x <= b))
    density = kernel_density_upper(t, t, a, b, **parameters)
    return min(Fraction(1), outward_upper((b-a)*density, parameters.get("digits", 60)))


def transported_error_bound(errors, mass_upper, *, time_end, span,
                            bound, diffusion, holder_p=(2, 4, 8), digits=60):
    """Uniform over bounded adapted drifts, via Girsanov and Holder.
    span=1 for a fixed-time error; span=duration for a residual block.
    Masses are passive killed masses on disjoint spatial cells. Omitted
    regions must have zero error or a separate valid bound.
    """
    errors, masses = list(map(rational, errors)), list(map(rational, mass_upper))
    time_end, span, bound, diffusion = map(rational, (time_end, span, bound, diffusion))
    if (not errors or len(errors) != len(masses) or time_end < 0 or span < 0
            or bound < 0 or diffusion <= 0 or any(x < 0 for x in errors+masses)):
        raise ValueError("nonnegative errors/masses and valid parameters required")
    if any(mass > span for mass in masses):
        raise ValueError("each passive mass must not exceed the reference measure span")
    if (type(holder_p) not in (tuple, list) or not holder_p
            or any(type(p) is not int or not 2 <= p <= 16 for p in holder_p)):
        raise ValueError("bounded integer Holder exponents required")
    maximum = max(errors)
    candidates = {"uniform": outward_upper(maximum*span, digits)}
    for p in holder_p:
        powers = [root_interval(error**p, p-1, digits)[1] for error in errors]
        norm_power = min(sum((mass*power for mass, power in zip(masses, powers)),
                             Fraction(0)), span*max(powers))
        norm_upper = root_interval(span*norm_power**(p-1), p, digits)[1]
        exponential = exp_interval((p-1)*bound*bound*time_end/(4*diffusion), digits)[1]
        candidates["holder_"+str(p)] = outward_upper(exponential*norm_upper, digits)
    return dict(upper=min(candidates.values()), candidates=candidates,
                interpretation="continuous-law bound conditional on complete valid coverage/errors")


def lower_boundary_error(trace_interval, target):
    lo, hi = map(rational, trace_interval)
    target = rational(target)
    if lo > hi:
        raise ValueError("ordered trace interval required")
    return max(abs(lo-target), abs(hi-target))


def energy_short_window_upper(horizon, bound, temperature, diffusion):
    horizon, bound, lam, diffusion = map(rational, (horizon, bound, temperature, diffusion))
    if horizon < 0 or bound < 0 or lam <= 0 or diffusion <= 0:
        raise ValueError("admitted short-window parameters required")
    return lam*bound*bound*horizon/(4*diffusion)


def first_hit_upper(toward_drift, diffusion, horizon, distance, digits=60):
    """Coarse rigorous CDF upper bound; not a point-value approximation."""
    d, diffusion, t, x = map(rational, (toward_drift, diffusion, horizon, distance))
    if diffusion <= 0 or t < 0 or x < 0 or (not t and not x):
        raise ValueError("D>0,t>=0,x>=0 with the incompatible corner excluded")
    if not t:
        return Fraction(0)
    if not x:
        return Fraction(1)
    gap = max(Fraction(0), x-max(d, Fraction(0))*t)
    return decay_upper(gap*gap/(4*diffusion*t), digits)


def first_hit_lower(toward_drift, diffusion, horizon, distance, digits=60):
    """Coarse lower CDF bound from a density comparison.
    Zero means an unresolved lower bound, not zero event probability.
    """
    d, diffusion, t, x = map(rational, (toward_drift, diffusion, horizon, distance))
    if diffusion <= 0 or t < 0 or x < 0 or (not t and not x):
        raise ValueError("D>0,t>=0,x>=0 with the incompatible corner excluded")
    if not t:
        return Fraction(0)
    if not x:
        return Fraction(1)
    pi_low, pi_high = pi_interval(digits)
    denominator_squared = pi_low*diffusion*t
    denominator_lower = max(root_interval(denominator_squared, 2, digits)[0],
                            min(denominator_squared, Fraction(1)))
    linear = max(Fraction(0), 1-x/denominator_lower)
    z_squared = x*x/(4*diffusion*t)
    mills = Fraction(0)
    if z_squared <= 1024:
        z_low, z_high = root_interval(z_squared, 2, digits)
        pi_root_upper = root_interval(pi_high, 2, digits)[1]
        mills = (2*z_low/(2*z_high*z_high+1)
                 *exp_interval(-z_squared, digits)[0]/pi_root_upper)
    zero_drift_lower = max(linear, mills)
    if not zero_drift_lower:
        return Fraction(0)
    exponent = d*x/(2*diffusion)-d*d*t/(4*diffusion)
    if exponent < -1024:
        return Fraction(0)
    return exp_interval(exponent, digits)[0]*zero_drift_lower

def outward_upper(value, digits=32):
    """Round a proved upper bound outward; never a numerical tolerance."""
    value = rational(value)
    scale = _precision(digits)
    return Fraction(_ceil(value*scale), scale)


def outward_lower(value, digits=32):
    value = rational(value)
    scale = _precision(digits)
    return Fraction(_floor(value*scale), scale)


def erfc_upper_from_square(square, digits=32):
    """Strict rational upper bound for erfc(sqrt(square)), square>=0.

    Odd Taylor partial integrals are lower bounds for integral_0^z exp(-w^2)dw.
    The Mills and Chernoff bounds remain valid for the complete nonnegative ray.
    """
    square = rational(square)
    if square < 0:
        raise ValueError("nonnegative squared argument required")
    if not square:
        return Fraction(1)
    zlow, _ = root_interval(square, 2, digits)
    pilow, pihi = pi_interval(digits)
    pirootlow = root_interval(pilow, 2, digits)[0]
    pirootup = root_interval(pihi, 2, digits)[1]
    decay = decay_upper(square, digits)
    candidates = [Fraction(1), decay]
    if zlow:
        candidates.append(decay/(pirootlow*zlow))
    order = 15 if zlow <= 1 else 31 if zlow <= 2 else 47 if zlow <= 3 else None
    if order is not None:
        term = partial = zlow
        for k in range(order):
            term *= -zlow*zlow*Fraction(2*k+1, (k+1)*(2*k+3))
            partial += term
        candidates.append(1-2*max(Fraction(0), partial)/pirootup)
    if min(candidates) < 0:
        raise ArithmeticError("analytic erfc upper bounds contradict nonnegativity")
    return min(Fraction(1), outward_upper(min(candidates), digits))


def reflection_first_hit_upper(toward_drift, diffusion, horizon, distance, digits=32):
    """Reflection-principle upper bound, with rational outward erfc evaluation."""
    d, diffusion, t, x = map(rational, (toward_drift, diffusion, horizon, distance))
    if diffusion <= 0 or t < 0 or x < 0 or (not t and not x):
        raise ValueError("admitted first-hit arguments required")
    if not t:
        return Fraction(0)
    if not x:
        return Fraction(1)
    gap = max(Fraction(0), x-max(d, Fraction(0))*t)
    return erfc_upper_from_square(gap*gap/(4*diffusion*t), digits)
