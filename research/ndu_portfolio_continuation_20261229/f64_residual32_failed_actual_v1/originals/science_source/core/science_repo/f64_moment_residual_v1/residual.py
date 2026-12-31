"""Residual-based root enclosure; this module never calls a root solver."""
from .arithmetic import Arithmetic, MAX_OPERATIONS, Work
from .contract import (CountAtomWords, Interval, MAX_ATOMS, MAX_COUNT,
                       ProfileWords, ResidualEnclosure, WordProblem)
from .f64_words import ceil_nonnegative_word, decode_word, minimum_scale
from .transcendental import log_cosh_interval, sqrt_grid96
from .wire import input_wire, output_wire


def _admit(problem, a):
    w = a.work
    w.check(type(problem) is WordProblem, "PROBLEM_TYPE")
    w.check(type(problem.profile) is ProfileWords, "PROFILE_TYPE")
    w.check(type(problem.atoms) is tuple and 1 <= len(problem.atoms) <= MAX_ATOMS,
            "ATOMS_SHAPE")
    p = problem.profile
    parameters = tuple(decode_word(word, a) for word in
                       (p.delta, p.rho, p.lam, p.beta, p.bound, p.reward_bound))
    delta, rho, lam, beta, bound, reward_bound = parameters
    zero, one, million = a.rational(0), a.rational(1), a.rational(1000000)
    scale_min = minimum_scale(a)
    for value in parameters:
        w.check(a.compare(value, zero) >= 0, "PROFILE_NONNEGATIVE")
    w.check(a.compare(delta, scale_min) >= 0 and a.compare(delta, million) <= 0,
            "DELTA_DOMAIN")
    w.check(a.compare(bound, scale_min) >= 0 and a.compare(bound, a.rational(4)) <= 0,
            "BOUND_DOMAIN")
    w.check(a.compare(rho, lam) > 0 and a.compare(rho, million) <= 0, "RHO_LAMBDA")
    w.check(a.compare(reward_bound, million) <= 0, "REWARD_BOUND_DOMAIN")
    w.check(a.compare(a.multiply(beta, bound), one) <= 0, "BETA_BOUND")
    kappa = a.subtract(rho, lam)
    if a.compare(bound, one) < 0:
        correction = a.subtract(bound, a.divide(a.multiply(bound, bound), a.rational(2)))
    else:
        correction = a.rational(1, 2)
    capacity = a.add(a.multiply(kappa, bound), a.multiply(lam, correction))
    w.check(a.compare(capacity, reward_bound) > 0, "REAL_RANGE_CAPACITY")
    reward = decode_word(problem.reward, a)
    point = decode_word(problem.candidate, a)
    minus_bound, minus_reward = a.negate(bound), a.negate(reward_bound)
    w.check(a.compare(reward, minus_reward) >= 0 and a.compare(reward, zero) <= 0,
            "REWARD_DOMAIN")
    w.check(a.compare(point, minus_bound) >= 0 and a.compare(point, zero) <= 0,
            "CANDIDATE_DOMAIN")
    total, atoms = 0, []
    for atom in problem.atoms:
        w.check(type(atom) is CountAtomWords, "ATOM_TYPE")
        w.check(type(atom.count) is int and 0 <= atom.count < 1 << 32, "COUNT_WORD")
        value = decode_word(atom.value, a)
        w.check(a.compare(value, minus_bound) >= 0 and a.compare(value, zero) <= 0,
                "CONTINUATION_DOMAIN")
        w.begin("count_sum")
        total += atom.count
        w.done()
        atoms.append((atom.count, value))
    w.check(1 <= total <= MAX_COUNT, "COUNT_TOTAL")
    return parameters, reward, point, tuple(atoms), total


def _moments(atoms, total, a):
    first = a.rational(0)
    for count, value in atoms:
        first = a.add(first, a.multiply(a.rational(count), value))
    mass = a.rational(total)
    mean = a.divide(first, mass)
    second = a.rational(0)
    for count, value in atoms:
        centered = a.subtract(value, mean)
        square = a.multiply(centered, centered)
        second = a.add(second, a.multiply(a.rational(count), square))
    return mean, a.divide(second, mass)


def enclose_residual(problem, *, deadline_ns, operation_limit=MAX_OPERATIONS):
    work = Work(deadline_ns, operation_limit)
    a = Arithmetic(work)
    parameters, reward, point, atoms, total = _admit(problem, a)
    delta, rho, lam, beta, bound, _ = parameters
    zero, one = a.rational(0), a.rational(1)
    mean, variance = _moments(atoms, total, a)
    work.check(a.compare(variance, zero) >= 0, "VARIANCE_POSTCONDITION")
    if a.compare(beta, zero) == 0:
        square_root, risk = None, Interval(zero, zero)
    elif a.compare(variance, zero) == 0:
        square_root, risk = Interval(one, one), Interval(zero, zero)
    else:
        square_root = sqrt_grid96(a.add(one, a.divide(variance, delta)), a)
        numerator = a.multiply(beta, variance)
        risk = Interval(a.divide(numerator, a.add(square_root.upper, one)),
                        a.divide(numerator, a.add(square_root.lower, one)))
    base_rhs = a.add(mean, a.multiply(delta, reward))
    rhs = Interval(a.subtract(base_rhs, risk.upper), a.subtract(base_rhs, risk.lower))
    linear = a.multiply(a.add(one, a.multiply(delta, rho)), point)
    if a.compare(lam, zero) == 0:
        logarithm, h_point = None, Interval(linear, linear)
    else:
        logarithm = log_cosh_interval(point, a)
        multiplier = a.multiply(delta, lam)
        h_point = Interval(a.add(linear, a.multiply(multiplier, logarithm.lower)),
                           a.add(linear, a.multiply(multiplier, logarithm.upper)))
    residual = Interval(a.subtract(h_point.lower, rhs.upper),
                        a.subtract(h_point.upper, rhs.lower))
    d_lower = a.add(one, a.multiply(delta, a.subtract(rho, lam)))
    d_upper = a.add(one, a.multiply(delta, a.add(rho, lam)))
    absolute_max = a.maximum(a.absolute(residual.lower), a.absolute(residual.upper))
    error_upper = a.minimum(bound, a.divide(absolute_max, d_lower))
    if a.compare(residual.lower, zero) <= 0 and a.compare(residual.upper, zero) >= 0:
        error_lower = zero
    else:
        absolute_min = a.minimum(a.absolute(residual.lower), a.absolute(residual.upper))
        error_lower = a.divide(absolute_min, d_upper)
    error = Interval(error_lower, error_upper)
    root = Interval(a.maximum(a.negate(bound), a.subtract(point, error_upper)),
                    a.minimum(zero, a.add(point, error_upper)))
    for interval in (risk, rhs, h_point, residual, root, error):
        work.check(a.compare(interval.lower, interval.upper) <= 0, "INTERVAL_POSTCONDITION")
    upper_word = ceil_nonnegative_word(error_upper, problem.profile.bound, a)
    words = input_wire(problem, work)
    optional_sqrt = (None, None) if square_root is None else (square_root.lower, square_root.upper)
    optional_log = (None, None) if logarithm is None else (logarithm.lower, logarithm.upper)
    coordinates = (mean, variance, *optional_sqrt, risk.lower, risk.upper, *optional_log,
                   h_point.lower, h_point.upper, rhs.lower, rhs.upper,
                   residual.lower, residual.upper, root.lower, root.upper,
                   error.lower, error.upper, d_lower, d_upper)
    wire = output_wire(words, coordinates, upper_word, a)
    result = ResidualEnclosure(words, mean, variance, square_root, risk, logarithm,
                               h_point, rhs, residual, root, error, d_lower, d_upper,
                               upper_word, wire, work.finish())
    work.time_gate()
    return result
