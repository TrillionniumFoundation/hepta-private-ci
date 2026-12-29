"""Readout, output and actor boxes; no QVI or neural model is executed."""
from fractions import Fraction as F
from interval_core import Interval, point, fraction
from model_contract import LOW, SPAN, KAPPA, FLOOR, INTERIOR


def affine(engine, coefficients, bias, box):
    if len(coefficients) != len(box):
        raise ValueError('Affine coordinates must have equal widths')
    return engine.add(point(bias), engine.sum(
        engine.mul(point(a), x) for a, x in zip(coefficients, box)))


def readout_boxes(engine, boundary):
    if len(boundary) != 8 or not 0 < KAPPA < 1:
        raise ValueError('Eight boundary coordinates and positive relaxation required')
    root = tuple(engine.sub(engine.div(engine.mul(point(2),
        engine.sub(point(b), point(LOW))), point(SPAN)), point(1)) for b in boundary)
    boxes = [root]
    for ticks in (16, 32):
        rho = fraction((1-KAPPA)**ticks)
        spread = point(1-rho)
        boxes.append(tuple(engine.add(engine.mul(point(rho), r),
            Interval(-spread.hi, spread.hi)) for r in root))
    return tuple(boxes)


def softmax_boxes(engine, weights, bias, box):
    width = len(bias)
    if not 2 <= width <= 10 or len(weights) != len(box):
        raise ValueError('Frozen softmax layout is invalid')
    if any(len(row) != width for row in weights):
        raise ValueError('Frozen softmax row width is invalid')
    differences = {}
    for j in range(width):
        for k in range(j+1, width):
            delta = affine(engine, tuple(fraction(row[k]-row[j]) for row in weights),
                           fraction(bias[k]-bias[j]), box)
            positive = engine.exp(delta)
            differences[(j, k)] = positive
            differences[(k, j)] = (engine.div(point(1), positive) if positive.lo > 0
                else engine.exp(engine.neg(delta)))
    result = []
    for j in range(width):
        denominator = engine.add(point(1), engine.sum(differences[(j, k)]
            for k in range(width) if k != j))
        result.append(engine.clip(engine.div(point(1), denominator), 0, 1))
    if sum(v.lo for v in result) > 1 or sum(v.hi for v in result) < 1:
        raise ArithmeticError('Outward softmax boxes lost the common simplex')
    return tuple(result)


def output_boxes(engine, head, box):
    token = softmax_boxes(engine, tuple(tuple(row[:10]) for row in head.head_w),
                          tuple(head.head_b[:10]), box)
    pixels = tuple(engine.sigmoid(affine(engine,
        tuple(row[k] for row in head.head_w), head.head_b[k], box)) for k in range(10, 42))
    return {'token': token, 'missing_pixels': pixels}


def stop_box(engine, head, box, encoded, generation):
    if generation not in (0, 1) or len(encoded) != 5:
        raise ValueError('Only the two charged nonterminal decision stages are used')
    clock = (F(generation, 2), F(39-18*generation, 40))
    features = tuple(box)+tuple(point(x) for x in encoded)+tuple(point(x) for x in clock)
    soft = softmax_boxes(engine, head.actor_w, head.actor_b, features)[0]
    return engine.clip(engine.add(point(FLOOR), engine.mul(point(INTERIOR), soft)),
                       FLOOR, FLOOR+INTERIOR)
