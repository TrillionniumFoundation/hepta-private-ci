"""Nonnegative matrix exponential enclosures using only unbounded integers."""
from fractions import Fraction
from math import factorial, isfinite

BITS = 128
SCALE = 1 << BITS
TERMS = 40
MAX_SQUARINGS = 32

def exact(value):
    if type(value) is Fraction:
        return value
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and isfinite(value):
        return Fraction.from_float(value)
    raise ValueError('FINITE_REAL_WORD_REQUIRED')

def down(value):
    q = exact(value)
    return q.numerator * SCALE // q.denominator

def up(value):
    q = exact(value)
    return -((-q.numerator * SCALE) // q.denominator)

def identity(n):
    return [[SCALE if i == j else 0 for j in range(n)] for i in range(n)]

def multiply(a, b, *, upper, divide=1):
    n = len(a)
    denominator = SCALE * divide
    columns = list(zip(*b))
    result = []
    for row in a:
        values = []
        for column in columns:
            value = sum(x*y for x,y in zip(row,column))
            if value < 0:
                raise ArithmeticError('NONNEGATIVE_INTERVAL_REQUIRED')
            values.append((value+denominator-1)//denominator if upper else value//denominator)
        result.append(values)
    return result

def scalar_multiply(a, coefficient, *, upper):
    return [[(x*coefficient+SCALE-1)//SCALE if upper else x*coefficient//SCALE
             for x in row] for row in a]

def tail(bound):
    bound = exact(bound)
    if not 0 <= bound <= Fraction(1,2):
        raise ValueError('TAYLOR_DOMAIN')
    return bound**(TERMS+1) / factorial(TERMS+1) / (1-bound/Fraction(TERMS+2))

def inverse_exp_box(value):
    value = exact(value)
    total = term = Fraction(1)
    for k in range(1, TERMS+1):
        term *= value/k
        total += term
    return down(1/(total+tail(value))), up(1/total)

def exponential_box(generator, duration):
    n = len(generator)
    if not 1 <= n <= 33 or any(len(row) != n for row in generator):
        raise ValueError('MATRIX_SHAPE')
    q = [[exact(x) for x in row] for row in generator]
    dt = exact(duration)
    if not 0 < dt <= 2:
        raise ValueError('DURATION_DOMAIN')
    if any(q[i][j] < 0 for i in range(n) for j in range(n) if i != j):
        raise ValueError('NON_METZLER_INPUT_NO_SILENT_CLIP')
    nu = max(Fraction(0), max(-q[i][i] for i in range(n)))
    shifted = [[q[i][j]+(nu if i == j else 0) for j in range(n)] for i in range(n)]
    if any(x < 0 for row in shifted for x in row):
        raise ArithmeticError('SHIFT_DOMAIN')
    row_bound = max(sum(row) for row in shifted)
    s = 0
    while dt*max(nu,row_bound)/(1 << s) > Fraction(1,2):
        s += 1
        if s > MAX_SQUARINGS:
            raise ValueError('SCALING_BUDGET')
    tau = dt/(1 << s)
    lam = tau*nu
    radius = tau*row_bound
    blo = [[down(tau*x) for x in row] for row in shifted]
    bhi = [[up(tau*x) for x in row] for row in shifted]
    lower = identity(n)
    upper = identity(n)
    term_lo = identity(n)
    term_hi = identity(n)
    for k in range(1,TERMS+1):
        term_lo = multiply(term_lo,blo,upper=False,divide=k)
        term_hi = multiply(term_hi,bhi,upper=True,divide=k)
        lower = [[x+y for x,y in zip(a,b)] for a,b in zip(lower,term_lo)]
        upper = [[x+y for x,y in zip(a,b)] for a,b in zip(upper,term_hi)]
    tail_word = up(tail(radius))
    upper = [[x+tail_word for x in row] for row in upper]
    scalar_lo,scalar_hi = inverse_exp_box(lam)
    lower = scalar_multiply(lower,scalar_lo,upper=False)
    upper = scalar_multiply(upper,scalar_hi,upper=True)
    for _ in range(s):
        lower = multiply(lower,lower,upper=False)
        upper = multiply(upper,upper,upper=True)
        if max(sum(row) for row in upper) > 4*SCALE:
            raise ArithmeticError('ENCLOSURE_ROW_MASS_RESOURCE_BOUND')
    if any(not 0 <= l <= u for a,b in zip(lower,upper) for l,u in zip(a,b)):
        raise ArithmeticError('OUTPUT_INTERVAL_ORDER')
    return lower,upper,{'dimension':n,'bits':BITS,'Taylor_terms':TERMS,
        'squarings':s,'integer_matrix_products':2*(TERMS+s),
        'scaled_lambda_upper_word':up(lam),'scaled_row_norm_upper_word':up(radius),
        'Taylor_tail_upper_word':tail_word,'output_scale':SCALE}
