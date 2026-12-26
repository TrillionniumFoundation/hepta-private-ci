"""Exact B3 deposition; supplied by the independent mathematical reviewer."""
from fractions import Fraction

def weights_phase(base, t, delta):
    if type(base) is not int or type(t) is not Fraction or type(delta) is not Fraction:
        raise ValueError('Integer base and exact Fraction phase/spacing required')
    if not 0 <= t <= 1 or delta <= 0:
        raise ValueError('Phase in [0,1] and positive spacing required')
    one = Fraction(1)
    weights = ((one-t)**3/6, (3*t**3-6*t*t+4)/6,
               (-3*t**3+3*t*t+3*t+1)/6, t**3/6)
    dx = (-(one-t)**2/(2*delta), (9*t*t-12*t)/(6*delta),
          (-9*t*t+6*t+3)/(6*delta), t*t/(2*delta))
    return {'indices': (base-1,base,base+1,base+2), 'weights': weights, 'dx': dx}

def deposit_at_x(x, delta, J):
    if type(x) is not Fraction or type(delta) is not Fraction or type(J) is not int:
        raise ValueError('Exact Fraction x/spacing and integer grid size required')
    if delta <= 0 or J < 5 or not 2*delta < x < (J-2)*delta:
        raise ValueError('Strictly interior full support required')
    coordinate = x/delta-Fraction(1,2)
    base = coordinate.numerator//coordinate.denominator
    result = weights_phase(base,coordinate-base,delta)
    if min(result['indices']) < 0 or max(result['indices']) >= J:
        raise ValueError('No boundary truncation or normalization is permitted')
    return result
