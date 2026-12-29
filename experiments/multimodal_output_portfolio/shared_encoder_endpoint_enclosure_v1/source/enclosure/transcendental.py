"""Fixed-degree exp/log1p enclosures; no floating transcendental evaluations."""
from .arithmetic import Interval, SCALE

EXP_DEGREE = 32
LOG_TERMS = 64
MAX_ABS_ARGUMENT = 128

def exp_point(word, work):
    work.hit("exp_endpoint", word)
    if abs(word) > MAX_ABS_ARGUMENT*SCALE:
        raise ValueError("exponential argument limit")
    if word == 0:
        return Interval(SCALE, SCALE, work)
    negative = word < 0
    magnitude = abs(word)
    halvings = 0
    while magnitude > (SCALE << halvings)//4:
        halvings += 1
    argument = Interval.ratio(magnitude, SCALE << halvings, work)
    if argument.lo < 0 or argument.hi > SCALE//4:
        raise ValueError("reduced exponential argument")
    term = Interval(SCALE, SCALE, work)
    polynomial = term
    for n in range(1, EXP_DEGREE+1):
        term = term*argument/n
        polynomial = polynomial+term
    first_tail = term*argument/(EXP_DEGREE+1)
    tail = first_tail/(1-argument/(EXP_DEGREE+2))
    result = Interval(polynomial.lo, (polynomial+tail).hi, work)
    for _ in range(halvings):
        result = result.square()
    return 1/result if negative else result

def exp_interval(value):
    value.work.hit("exp_interval", value.lo, value.hi)
    left = exp_point(value.lo, value.work)
    if value.lo == value.hi:
        return left
    right = exp_point(value.hi, value.work)
    return Interval(left.lo, right.hi, value.work)

def log1p_unit(value):
    value.work.hit("log1p_unit", value.lo, value.hi)
    if value.lo < 0 or value.hi > SCALE:
        raise ValueError("log1p input must lie in [0,1]")
    ratio = value/(2+value)
    ratio_squared = ratio.square()
    power = ratio
    polynomial = Interval(0, 0, value.work)
    for n in range(LOG_TERMS):
        polynomial = polynomial+power/(2*n+1)
        power = power*ratio_squared
    tail = 2*power/((2*LOG_TERMS+1)*(1-ratio_squared))
    polynomial = 2*polynomial
    return Interval(polynomial.lo, (polynomial+tail).hi, value.work).intersect(low=0)

def log_cosh_nonpositive(value, log_two):
    if value.hi > 0:
        raise ValueError("nonpositive log-cosh domain required")
    exponential = exp_interval(2*value).intersect(low=0, high=SCALE)
    return (log1p_unit(exponential)-value-log_two).intersect(low=0)

def tanh_nonpositive(value):
    if value.hi > 0:
        raise ValueError("nonpositive tanh domain required")
    exponential = exp_interval(2*value).intersect(low=0, high=SCALE)
    return (-(1-exponential)/(1+exponential)).intersect(low=-SCALE, high=0)
