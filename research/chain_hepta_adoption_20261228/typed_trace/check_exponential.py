"""Recompute the inline HTE3 vectors with exact rationals and one final signed rounding."""
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from math import factorial
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
RS = '02c9ec06621ba5c5159a6b5a05a7beb79b759216883912ec2387aeaf8222cc41'
VECTORS = '78a71a5d9f76c7b164dd0a710cb37ccb5f0d8a26072c507fee1b2e2b5b0f332d'
R, S, F, Q = 2**102, 2**62, 2**48, 2**24


def check(value, why):
    if not value:
        raise ValueError(why)


def coefficient(rate, dt):
    check(0 <= rate < 2**128 and 0 < dt < 2**64, 'rate and interval')
    exact = Fraction(rate * dt, R)
    if exact > 64:
        return 0
    u = Fraction(round(exact * S / 256), S)
    a = S
    for k in range(14, 0, -1):
        a = round(S - u * a / k)
    for _ in range(8):
        a = round(Fraction(a * a, S))
    check(0 <= a <= S, 'retention range')
    return a


def step(old, drive, rate, dt):
    a = coefficient(rate, dt)
    value = round(Fraction(old * a + (drive * F) * (S - a), S))
    check(min(old, drive * F) <= value <= max(old, drive * F), 'state hull')
    return value


def project(value):
    return round(Fraction(value, F))


def array(text, name):
    m = re.search(r'const '+name+r': \[(?:u128|i128|i64); 151\] = \[([\s\d,]+)\];', text)
    check(m, 'array '+name)
    a = list(map(int, re.findall(r'\d+', m.group(1))))
    check(len(a) == 151, 'array length')
    return a


def report():
    source = (BASE/'temporal_trace_exponential.rs').read_bytes()
    check(sha256(source).hexdigest() == RS, 'kernel identity')
    text = source.decode('ascii')
    rates = array(text, 'RATES')
    check(all(a < b for a, b in zip(rates, rates[1:])), 'rate order')
    vectors = dict(rates=rates, outputs=[])
    grid = []
    for j, dt in enumerate((1000, 1000000, 86400000000)):
        x = [step(0, Q, rate, dt) for rate in rates]
        y = list(map(project, x))
        check(x == array(text, 'SCALED_'+str(j)) and y == array(text, 'READOUT_'+str(j)), 'full grid')
        vectors['outputs'].append(dict(dt=dt, internal=x, projected=y))
        grid.append(dict(dt_us=dt, coordinates=len(x), hidden_nonzero=sum(a != 0 for a in x),
                         projected_zero=y.count(0), nonzero_but_rounds_to_zero=sum(a != 0 and b == 0 for a,b in zip(x,y)),
                         projected_one=y.count(Q), exact_internal_one=x.count(Q*F),
                         projected_sum=sum(y), internal_sum=sum(x)))
    original = json.dumps(vectors, sort_keys=True, indent=1).encode()+b'\n'
    check(sha256(original).hexdigest() == VECTORS, 'reference file recreated')
    # Independently evaluate the closed-loop encoder test at coordinate 100.
    owner = []
    x = 0
    for i in range(3):
        drive = Q + project(x)
        x = drive * F if i == 0 else step(x, drive, rates[100], 10)
        owner.append([drive, x, project(x)])
    check(owner == [[Q, Q*F, Q], [2*Q, 5891738786960918582272, 20931661],
                    [37708877, 7061111092421412206006, 25086106]], 'owner')
    prior, drive = [-8*Q,8*Q,3,-3,-8*Q,8*Q,-Q], [8*Q,-8*Q,-4,4,8*Q,-8*Q,Q]
    signed = [step(a*F,b,r,1) for a,b,r in zip(prior, drive, [R,R,R,R,0,2**128-1,1])]
    check(signed == [9982747179359807520768, -9982747179359807520768, -401057906890198,
                    401057906890198, -8*Q*F, -8*Q*F, -Q*F], 'signed')
    check(list(map(project,signed))==[35465842,-35465842,-1,1,-8*Q,-8*Q,-Q], 'readout')
    half = Fraction(1, 2*S)
    e = half + half * Fraction(4,3) + Fraction(1, 4**15*factorial(15))
    for _ in range(8):
        e = 2*e + half
    # For x > 64, exp(-x) < 2^-64 since e > 2.
    check(Fraction(1,2**64) < e < Fraction(926,10**19), 'absolute coefficient bound')
    err = 16*e + Fraction(1,2**73)
    check(err < Fraction(1482,10**18), 'absolute one-step bound')
    with localcontext() as ctx:
        ctx.prec = 20
        ctx.rounding = 'ROUND_CEILING'
        ceil_decimal = lambda a: str(Decimal(a.numerator)/Decimal(a.denominator))
        return dict(kernel=RS,vectors=VECTORS,grid=grid,owner_drive_hidden_readout=owner,
                    matches=3*151, coefficient_error_upper=ceil_decimal(e),
                    normalized_state_step_upper=ceil_decimal(err),
                    normalized_readout_step_upper=ceil_decimal(err+Fraction(1,2**25)),
                    max_width=(8192-317)//40, checkpoint_B=317+40*151)


if __name__=='__main__':
    print(json.dumps(report(),indent=2,sort_keys=True))
