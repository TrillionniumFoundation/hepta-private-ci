"""Independent Decimal full-law evaluator and Newton root, without the VJP."""
from decimal import Decimal, localcontext
from fractions import Fraction

WEIGHT = ((.18, -.11, .09), (-.08, .14, .12), (.13, .06, -.10),
          (.07, -.12, .16), (-.16, .09, .11), (.12, .15, -.07),
          (.10, -.06, .13), (-.09, .08, .17))
BIAS, BASE, SCALE = (.10, -.15, .05), (.05, .02, .10), (.075, .0425, .15)
D = Decimal


def decimal(value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, Fraction):
        return D(value.numerator)/D(value.denominator)
    return D.from_float(value) if isinstance(value, float) else D(value)


def decimal_case(value):
    if isinstance(value, dict):
        return {k: decimal_case(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return tuple(decimal_case(v) for v in value)
    return decimal(value) if type(value) in (float, Fraction) else value


def softmax(logits):
    values = [decimal(x).exp() for x in logits]
    scale = sum(values)
    return tuple(x/scale for x in values)


def reference(case, precision=110):
    with localcontext() as context:
        context.prec = precision
        count = len(case['target_ids'])
        if case['mode'] == 'softmax':
            active = [(y, e) for y in range(count) for e in range(2) if case['mask'][y][e]]
            probabilities = softmax(tuple(case['joint_logits'][y][e] for y, e in active))
            mu = [[D(0), D(0)] for _ in range(count)]
            for (y, e), p in zip(active, probabilities):
                mu[y][e] = p
        else:
            mu = [[decimal(x) for x in row] for row in case['masses']]
        marginal = tuple(sum(row[e] for row in mu) for e in range(2))
        values, beliefs = [], []
        for e, child in enumerate(case['children']):
            if not marginal[e]:
                assert child is None
                values.append(None); beliefs.append(None)
                continue
            beta = tuple(row[e]/marginal[e] for row in mu)
            pi = softmax(child['logits'])
            moment = sum(beta[y]*pi[a]*(-4*decimal(child['rewards'][y][a])).exp()
                         for y in range(count) for a in range(len(pi)))
            values.append(-moment.ln()/4-decimal(child['future_fee']))
            beliefs.append(beta)
        q, p = marginal
        mean = sum(m*v for m, v in zip(marginal, values) if v is not None)
        delta = D(0) if not p or not q else values[1]-values[0]
        z = p.sqrt()*q.sqrt()*delta
        exp = (2*z).exp()
        tanh = (exp-1)/(exp+1)
        raw = tuple(sum(decimal(case['preference_features'][i])*decimal(WEIGHT[i][j])
                        for i in range(8))+decimal(BIAS[j]) for j in range(3))
        rho, cubic, amplitude = tuple(decimal(BASE[j])+decimal(SCALE[j])/(1+(-raw[j]).exp())
                                      for j in range(3))
        rhs, linear = mean-amplitude*tanh*tanh, 1+rho
        value = rhs/linear
        tolerance = D(10)**(-precision+18)
        for _ in range(100):
            following = value-(linear*value+cubic*value**3-rhs)/(linear+3*cubic*value*value)
            if following == value or abs(following-value) <= tolerance:
                value = following
                break
            value = following
        assert abs(linear*value+cubic*value**3-rhs) <= 10*tolerance
        return {'value': value-decimal(case['current_fee']), 'children': tuple(values),
                'beliefs': tuple(beliefs), 'marginals': marginal}
