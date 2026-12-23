"""Independent stdlib scalar F32-rounded arithmetic for fixed synthetic Adam cases."""
from fractions import Fraction
import math
import struct

GRADIENTS = ((-2, 3), (0.2, -0.4), (0, 0), (7, -1), (-0.01, 0.03), (1, 1))


def f32(value):
    result = struct.unpack('<f', struct.pack('<f', float(value)))[0]
    if not math.isfinite(result):
        raise ArithmeticError('Nonfinite scalar qualification value')
    return result


def reference_steps():
    p, first, second = [f32(3.99), f32(-3.99)], [0.0, 0.0], [0.0, 0.0]
    result = []
    b1, b2 = f32(Fraction(9, 10)), f32(Fraction(999, 1000))
    om1, om2 = f32(Fraction(1, 10)), f32(Fraction(1, 1000))
    lr, epsilon = f32(Fraction(1, 32)), f32(Fraction(1, 100000000))
    for step, declared in enumerate(GRADIENTS, 1):
        raw = [f32(value) for value in declared]
        norm = math.sqrt(sum(value*value for value in raw))
        scale = f32(1/max(1.0, norm))
        clipped = [f32(value*scale) for value in raw]
        c1, c2 = f32(1-Fraction(9, 10)**step), f32(1-Fraction(999, 1000)**step)
        projected = []
        for index, gradient in enumerate(clipped):
            first[index] = f32(f32(first[index]*b1)+f32(gradient*om1))
            square = f32(gradient*gradient)
            second[index] = f32(f32(second[index]*b2)+f32(square*om2))
            m_hat, v_hat = f32(first[index]/c1), f32(second[index]/c2)
            denominator = f32(f32(math.sqrt(v_hat))+epsilon)
            change = f32(lr*f32(m_hat/denominator))
            proposed = f32(p[index]-change)
            projected.append(int(abs(proposed) > 4))
            p[index] = min(4.0, max(-4.0, proposed))
        result.append(dict(step=step, parameters=tuple(p), first=tuple(first), second=tuple(second),
                           clipped=tuple(clipped), scale=scale, norm=norm, projected=tuple(projected)))
    return tuple(result)
