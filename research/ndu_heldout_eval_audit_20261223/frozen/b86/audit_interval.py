"""Independent rational enclosure of the frozen finite entropic output law."""
from fractions import Fraction as F
import math

BITS = 256
GRID = 1 << BITS
EXP_DEGREE = 80
LOG_TERMS = 512


def need(condition, message):
    if not condition:
        raise ValueError(message)


def down(value):
    return value.numerator // value.denominator


def up(value):
    return -((-value.numerator) // value.denominator)


def box(value):
    return down(value * GRID), up(value * GRID)


def exp_negative(value):
    """Odd/even Taylor polynomials enclose exp(-x) for 0 <= x <= 2."""
    need(isinstance(value, F) and 0 <= value <= 2, 'Declared exponential domain')
    polynomial = F(1)
    for k in range(EXP_DEGREE, 0, -1):
        polynomial = 1 - value * polynomial / k
    last = value ** EXP_DEGREE / math.factorial(EXP_DEGREE)
    lower, upper = polynomial - last, polynomial
    need(0 < lower <= upper <= 1, 'Positive alternating polynomial bounds')
    return down(lower * GRID), up(upper * GRID)


def multiply(left, right):
    need(0 <= left[0] <= left[1] and 0 <= right[0] <= right[1],
         'Nonnegative interval product')
    return left[0]*right[0] // GRID, -((-left[1]*right[1]) // GRID)


def negative_log(value):
    """atanh series with outward integer arithmetic and an explicit positive tail."""
    need(isinstance(value, F) and F(1, 8) <= value <= 1, 'Declared log domain')
    if value == 1:
        return F(0), F(0)
    z = (1-value)/(1+value)
    zbox = box(z)
    square = multiply(zbox, zbox)
    power = zbox
    lower = upper = 0
    for k in range(LOG_TERMS):
        denominator = 2*k + 1
        lower += power[0] // denominator
        upper += -((-power[1]) // denominator)
        power = multiply(power, square)
    z_upper = F(zbox[1], GRID)
    need(0 <= z_upper < 1, 'Convergent atanh argument')
    tail = 2 * F(power[1], GRID) / ((2*LOG_TERMS+1)*(1-z_upper*z_upper))
    return F(2*lower, GRID), F(2*upper, GRID)+tail


def enclosure(atoms):
    """Enclose CE of original Q32 rewards, with exact positive integer masses."""
    need(isinstance(atoms, list) and len(atoms) == 584, 'Eight complete 73-leaf trees')
    total, rewards, sums = 0, [], [0, 0]
    cache = {}
    for atom in atoms:
        need(set(atom) == {'count', 'reward_q32_raw', 'continuation_f64_bits'},
             'Exact finite-law atom fields')
        count, raw = atom['count'], atom['reward_q32_raw']
        need(type(count) is int and 0 < count <= 1024 and type(raw) is int
             and -(1 << 32) <= raw <= (1 << 32)
             and atom['continuation_f64_bits'] == '0000000000000000',
             'Positive mass, bounded Q32 reward and zero continuation')
        reward = F(raw, 1 << 32)
        if raw not in cache:
            cache[raw] = exp_negative(1+reward)
        lo, hi = cache[raw]
        sums[0] += count*lo
        sums[1] += count*hi
        total += count
        rewards.append(reward)
    need(total == 8192, 'Exact mixture mass')
    if len(set(rewards)) == 1:
        lo = hi = rewards[0]
    else:
        moment_lower, moment_upper = (F(v, GRID*total) for v in sums)
        lo = negative_log(moment_upper)[0]-1
        hi = negative_log(moment_lower)[1]-1
    need(lo <= hi, 'Ordered independent CE bounds')
    return dict(lower=lo, upper=hi, atoms=len(atoms), total=total,
                distinct_rewards=len(cache), exp_degree=EXP_DEGREE,
                log_terms=LOG_TERMS, integer_precision=BITS)


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def recorded_endpoint(value):
    need(set(value) == {'numerator', 'denominator'}, 'Exact recorded rational endpoint')
    numerator, denominator = int(value['numerator']), int(value['denominator'])
    need(denominator > 0 and str(numerator) == value['numerator']
         and str(denominator) == value['denominator'], 'Canonical recorded rational')
    return F(numerator, denominator)


def verify_record(atoms, record):
    independent = enclosure(atoms)
    lower = recorded_endpoint(record['ce_interval']['lower'])
    upper = recorded_endpoint(record['ce_interval']['upper'])
    need(lower <= independent['lower'] <= independent['upper'] <= upper,
         'Original CE interval must contain the independently enclosed value')
    return {**{k: v for k, v in independent.items() if k not in ('lower', 'upper')},
            'passed': True, 'independent_lower': pair(independent['lower']),
            'independent_upper': pair(independent['upper']),
            'recorded_lower': pair(lower), 'recorded_upper': pair(upper)}
