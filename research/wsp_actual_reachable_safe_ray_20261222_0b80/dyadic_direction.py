"""Exact cached-feature directional arithmetic, no NumPy or model import."""
from fractions import Fraction as F
import math
import struct


def need(condition, message):
    if not condition:
        raise ValueError(message)


def words(raw, n):
    need(type(raw) is bytes and len(raw) == 8 * n, "exact F64 byte extent")
    values = struct.unpack("<" + "d" * n, raw)
    need(all(math.isfinite(x) for x in values), "finite F64 words")
    return values


def scaled(values):
    values = [x if isinstance(x, F) else F(x) for x in values]
    need(len(values) == 49, "one fixed affine feature block")
    need(all(x.denominator & (x.denominator - 1) == 0 for x in values), "dyadic coefficients")
    exponent = max(x.denominator.bit_length() - 1 for x in values)
    need(exponent <= 1074, "binary64-derived denominator exponent")
    integers = [x.numerator << (exponent - x.denominator.bit_length() + 1) for x in values]
    need(max(abs(x).bit_length() for x in integers) <= 1100, "bounded directional integers")
    return integers, exponent


def direction(parent_raw, reference_raw):
    p, r = words(parent_raw, 196), words(reference_raw, 196)
    mutable = [i for block in range(3) for i in (*range(48 * block, 48 * (block + 1)), 192 + block)]
    protected = [*range(144, 192), 195]
    need(all(parent_raw[8*i:8*i+8] == reference_raw[8*i:8*i+8] for i in protected), "49 protected parameter words")
    need(max(abs(x) for x in p + r) <= 16, "fixed parameter magnitude cap")
    delta = [F(r[i]) - F(p[i]) for i in mutable]
    blocks = [scaled(delta[i:i+49]) for i in range(0, 147, 49)]
    rho = sum((F(p[i]) ** 2 for i in mutable), F(0)) / 4
    norm = sum((x*x for x in delta), F(0))
    need(norm <= rho, "original reference radius")
    return dict(parent=p, reference=r, mutable=mutable, protected=protected,
                blocks=blocks, rho=rho, norm=norm, delta=delta)


def slopes(hidden, blocks):
    need(len(hidden) == 48 and all(math.isfinite(x) and -1 <= x <= 1 for x in hidden), "cached tanh features")
    h, he = scaled([*hidden, 1])
    answer = []
    for d, de in blocks:
        total = sum(x*y for x, y in zip(d, h))
        need(abs(total).bit_length() <= 2210 and de + he <= 2148, "exact dot extent")
        answer.append(F(total, 1 << (de + he)))
    return answer


def construct(alpha, parameter, parent_raw, reference_raw):
    a = F(alpha)
    need(math.isfinite(alpha) and 0 <= a <= 1, "binary64 amplitude")
    if a == 0:
        body = parent_raw
    elif a == 1:
        body = reference_raw
    else:
        body = bytearray(parent_raw)
        for i, delta in zip(parameter['mutable'], parameter['delta']):
            if delta:
                value = float(F(parameter['parent'][i]) + a * delta)
                body[8*i:8*i+8] = struct.pack('<d', value)
        body = bytes(body)
    values = words(body, 196)
    need(all(body[8*i:8*i+8] == parent_raw[8*i:8*i+8] for i in parameter['protected']), "candidate protected words")
    actual = [F(values[i]) - F(parameter['parent'][i]) for i in parameter['mutable']]
    norm = sum((x*x for x in actual), F(0))
    need(norm <= parameter['rho'], "serialized candidate radius")
    return body, dict(alpha_hex=alpha.hex(), alpha_exact=str(a),
        changed_words=sum(body[8*i:8*i+8] != parent_raw[8*i:8*i+8] for i in range(196)),
        norm_squared_exact=str(norm), rho_squared_exact=str(parameter['rho']),
        nonzero_numeric_deltas=sum(x != 0 for x in actual),
        squared_distance_to_reference=str(sum((F(values[i])-F(parameter['reference'][i]))**2 for i in parameter['mutable'])),
        protected_words_equal=True, actual_BLAS_winner_checked=False, production_admitted=False)


def qualification():
    checks = 0
    for case in range(32):
        delta = [F((case+3*j)%17-8, 1 << (j%15+1)) for j in range(49)]
        hidden = [float(F((case*5+j*7)%23-11, 16)) for j in range(48)]
        blocks = [scaled(delta), scaled([-x for x in delta]), scaled([F(0)]*49)]
        got = slopes(hidden, blocks)
        want = sum((x*F(y) for x,y in zip(delta,[*hidden,1])), F(0))
        need(got == [want,-want,F(0)], "independent Fraction dot qualification")
        checks += 3
    tiny=F(1,2**1074)
    exact_values=[F(32),F(-32),tiny,-tiny,F(1)-tiny,F(0),F(1,2**1000)]
    feature_values=[float(tiny),-float(tiny),math.nextafter(1.,0.),-1.,.5,0.]
    for case in range(8):
        delta=[exact_values[(case+j)%len(exact_values)] for j in range(49)]
        hidden=[feature_values[(case+3*j)%len(feature_values)] for j in range(48)]
        got=slopes(hidden,[scaled(delta),scaled([-x for x in delta]),scaled([F(0)]*49)])
        want=sum((x*F(y) for x,y in zip(delta,[*hidden,1])),F(0))
        need(got==[want,-want,F(0)],'extreme dyadic denominator qualification')
        checks+=3
    p=[.125]*196
    p[144]=-0.
    r=p.copy()
    mutable=[i for block in range(3) for i in (*range(48*block,48*(block+1)),192+block)]
    for i in mutable:
        r[i]+=.03125
    parent=struct.pack('<196d',*p)
    reference=struct.pack('<196d',*r)
    parameters=direction(parent,reference)
    for alpha in (0.,.25,.5,1.,float(tiny),math.nextafter(1.,0.),float(F(1,3))):
        body,result=construct(alpha,parameters,parent,reference)
        actual=words(body,196)
        for i in range(196):
            want=float(F(p[i])+F(alpha)*(F(r[i])-F(p[i]))) if i in mutable else p[i]
            need(struct.pack('<d',actual[i])==struct.pack('<d',want),'independent complete body layout/rounding')
        need(result['protected_words_equal'] and result['changed_words'] in (0,147),'construction support')
    return dict(families=40,exact_directional_dot_checks=checks,parameter_bodies=7,parameter_word_checks=1372,
                reference='direct Fraction multiply/sum and independent full196 parameter coordinate construction')
