"""Correlated ideal increments and saved machine residuals; source-only component.

The caller must prove baseline h/y enclosure identities, complete 110 physical
images, the common original q+ coefficients, target, actual words and epoch.
This code supplies conditional arithmetic, not a data or physical acceptance gate.
"""
import interval_math as im
from certified_activations import (G, checked, intersect, need, tanh, sigmoid,
                                    tanh_derivative, loss_derivative)
from pixel_ideal_gradient import vector, matrix, affine, beta_from_counts, DEN

R = G // 16
BASELINE_TICKS = 313600
PAIR_TICKS = 255820
MACHINE_TICKS = 113007
BASELINE_RESERVATION = 330000
PAIR_RESERVATION = 280000
MACHINE_RESERVATION = 140000


def baseline_states(contexts, first_weight, first_bias, second_weight,
                    second_bias, skip, checkpoint):
    """Enclose all ten ideal contexts once; these are not saved machine h/y."""
    need(callable(checkpoint), "paired_checkpoint")
    contexts = matrix(contexts, 10, 90)
    first_weight = matrix(first_weight, 32, 90)
    first_bias = vector(first_bias, 32)
    second_weight = matrix(second_weight, 64, 32)
    second_bias = vector(second_bias, 64)
    skip = vector(skip, 64)
    for j, context in enumerate(contexts):
        vector(context[:16], 16, unit=True, signed=True)
        vector(context[26:], 64, unit=True)
        need(all(context[16+k].lo == context[16+k].hi
                 == (G if j == k else 0) for k in range(10)),
             "same_ten_context_one_hot_order")
    hidden, images = [], []
    for context in contexts:
        checkpoint()
        h = tuple(tanh(affine(first_weight[k], context, first_bias[k]), checkpoint)
                  for k in range(32))
        y = tuple(sigmoid(affine(second_weight[l], h, skip[l] + second_bias[l]), checkpoint)
                  for l in range(64))
        hidden.append(h); images.append(y)
    checkpoint()
    return tuple(hidden), tuple(images)


def unit_states(hidden, images):
    hidden, images = matrix(hidden, 10, 32), matrix(images, 10, 64)
    for h, y in zip(hidden, images):
        vector(h, 32, unit=True, signed=True)
        vector(y, 64, unit=True)
    return hidden, images


def weights(target):
    target = vector(target, 64, unit=True)
    need(all(t.lo == t.hi for t in target), "exact_original_f32_target")
    omega = tuple(im.ONE + t.times(3) for t in target)
    total = im.total(omega)
    need(total.lo > 0, "positive_same_target_weight_sum")
    return target, tuple(w / total for w in omega)


def paired_increment(hidden, images, second_weight, target, counts, steps, checkpoint):
    """Enclose Phi(s)-Phi(0), a(0).s and all ten ideal image increments."""
    need(callable(checkpoint), "paired_checkpoint")
    checkpoint()
    hidden, images = unit_states(hidden, images)
    second_weight = matrix(second_weight, 64, 32)
    target, weight = weights(target)
    steps = vector(steps, 96)
    need(all(-R <= s.lo <= s.hi <= R for s in steps), "original_actual_word_radius")
    beta = beta_from_counts(counts)
    d, u = steps[:64], steps[64:]
    tu = tuple(intersect(tanh(v, checkpoint),
                         -max(abs(v.lo), abs(v.hi)), max(abs(v.lo), abs(v.hi)))
               for v in u)
    delta = directional = im.ZERO
    image_deltas = []
    for j in range(10):
        checkpoint()
        hprime = tuple(tanh_derivative(h) for h in hidden[j])
        dh, linear_h = [], []
        for k in range(32):
            denominator = im.ONE + hidden[j][k] * tu[k]
            need(denominator.lo >= G - R, "tanh_addition_positive_denominator")
            value = (tu[k] * hprime[k]) / denominator
            radius = max(abs(u[k].lo), abs(u[k].hi))
            dh.append(checked(intersect(value, -radius, radius)))
            linear_h.append(hprime[k] * u[k])
        row = []
        for l in range(64):
            v = affine(second_weight[l], dh, d[l])
            vlinear = affine(second_weight[l], linear_h, d[l])
            half = v.over(2)
            radius = max(abs(half.lo), abs(half.hi))
            t = intersect(tanh(half, checkpoint), -min(G, radius), min(G, radius))
            y = images[j][l]
            denominator = im.ONE + (y.times(2) - im.ONE) * t
            need(denominator.lo > 0, "sigmoid_addition_denominator_unresolved")
            dy = (((y * (im.ONE - y)) * t).times(2)) / denominator
            vradius = max(abs(v.lo), abs(v.hi))
            limit = min(G, (vradius + 3) // 4)
            dy = checked(intersect(dy, max(-limit, -y.hi),
                                    min(limit, G - y.lo)))
            row.append(dy)
            loss_delta = ((y - target[l]).times(2) + dy) * dy
            first = loss_derivative(y, target[l]) * vlinear
            bw = beta[j] * weight[l]
            delta = delta + bw * loss_delta
            directional = directional + bw * first
        image_deltas.append(tuple(row))
    checkpoint()
    return dict(ideal_increment=checked(delta), ideal_directional=checked(directional),
                ideal_Taylor_remainder=checked(delta - directional),
                ideal_image_deltas=tuple(image_deltas), machine_B=None,
                future_step_scope=None, endpoint_acceptance=None)


def machine_increment_residual(ideal_baseline_images, ideal_image_deltas,
                               machine_baseline_images, machine_image_deltas,
                               target, counts, score_residual, checkpoint):
    """Pair identity only at a fully saved endpoint; no new machine forward.

    machine_image_deltas must be outward conversions of exact word differences,
    not independently rounded endpoint intervals. score_residual encloses the
    exact original Rscore for the SAME full law, targets and saved output words.
    """
    need(callable(checkpoint), "paired_checkpoint")
    checkpoint()
    ideal = matrix(ideal_baseline_images, 10, 64)
    ideal_delta = matrix(ideal_image_deltas, 10, 64)
    machine = matrix(machine_baseline_images, 110, 64)
    machine_delta = matrix(machine_image_deltas, 110, 64)
    for row in ideal + machine:
        vector(row, 64, unit=True)
    for row in ideal_delta + machine_delta:
        vector(row, 64, unit=True, signed=True)
    target, weight = weights(target)
    need(type(counts) in (tuple, list) and len(counts) == 110
         and all(type(n) is int and 0 <= n <= DEN for n in counts)
         and sum(counts) <= DEN, "original_complete_110_masses")
    mass = tuple(im.Interval.ratio(n, DEN) for n in counts)
    total = im.ZERO
    for b in range(110):
        checkpoint()
        j = b if b < 10 else (b - 10) % 10
        for l in range(64):
            y0, dy, actual0, actual_delta = (ideal[j][l], ideal_delta[j][l],
                                            machine[b][l], machine_delta[b][l])
            e0, ed = actual0 - y0, actual_delta - dy
            coefficient = (actual0 - target[l]).times(2) + actual_delta + dy
            remainder = coefficient * ed + (e0 * dy).times(2)
            total = total + (mass[b] * weight[l]) * remainder
    answer = checked(score_residual) + total
    checkpoint()
    return dict(machine_minus_ideal_increment=checked(answer),
                scope="Saved point, conditional on the complete original data joins",
                future_machine_error_bound=None, unique_error_cause_identified=False,
                endpoint_acceptance=None)
