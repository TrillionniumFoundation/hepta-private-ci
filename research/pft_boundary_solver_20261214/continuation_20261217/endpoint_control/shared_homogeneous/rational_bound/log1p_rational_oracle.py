"""All-rational independent logarithm intervals, not a P8 verifier."""
from fractions import Fraction
def log1p_interval(delta, terms=24):
    if type(delta) is int:
        delta=Fraction(delta)
    if not isinstance(delta,Fraction) or not -1<delta<1:
        raise ValueError("Fraction delta must satisfy -1<delta<1")
    if type(terms) is not int or not 1<=terms<=10000:
        raise ValueError("bounded positive integer terms required")
    if not delta:
        return Fraction(0),Fraction(0)
    power=delta;partial=Fraction(0)
    for j in range(1,terms+1):
        partial += power/j if j%2 else -power/j
        power *= delta
    if delta>0:
        following=partial+(power/(terms+1) if (terms+1)%2 else -power/(terms+1))
        return min(partial,following),max(partial,following)
    tail=(-delta)**(terms+1)/(Fraction(terms+1)*(1+delta))
    return partial-tail,partial
def scalar_error_upper_squared(candidate,delta,terms=24):
    if type(candidate) is int:
        candidate=Fraction(candidate)
    if not isinstance(candidate,Fraction):
        raise ValueError("exact rational candidate required")
    lower,upper=log1p_interval(delta,terms)
    return max((candidate-lower)**2,(candidate-upper)**2)
def diagonal_error_upper_squared(candidates,deltas,terms=24):
    if len(candidates)!=len(deltas):
        raise ValueError("shape mismatch")
    return sum((scalar_error_upper_squared(c,d,terms)
                for c,d in zip(candidates,deltas)),Fraction(0))

def exp_interval(value, terms=24):
    if type(value) is int:
        value=Fraction(value)
    if not isinstance(value,Fraction) or not -1<value<1:
        raise ValueError("Fraction exponent must satisfy -1<value<1")
    if type(terms) is not int or not 1<=terms<=10000:
        raise ValueError("bounded positive integer terms required")
    if not value:
        return Fraction(1),Fraction(1)
    partial=term=Fraction(1)
    for j in range(1,terms+1):
        term=term*value/j
        partial+=term
    following=term*value/(terms+1)
    if value<0:
        return min(partial,partial+following),max(partial,partial+following)
    tail=following/(1-value/Fraction(terms+2))
    return partial,partial+tail
