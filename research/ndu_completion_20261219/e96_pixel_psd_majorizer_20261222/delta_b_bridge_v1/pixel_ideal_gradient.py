"""Fixed-context ideal pixel value/gradient, using certified real activations.

The ten contexts must already be bound to the complete 110 original physical
contexts and the unchanged epoch. Inputs are enclosing 160-grid intervals for
the exact retained words, not new approximate model parameters. No file loading,
model, AD, direction search, scientific acceptance, or machine-error bound.
"""
import interval_math as im
from certified_activations import (G, checked, intersect, need, sigmoid, tanh,
                                    square_unit, tanh_derivative, loss_derivative)

DEN = 1 << 208
ROW_TICK_RESERVATION = 400000
VALUE_ROW_TICK_RESERVATION = 350000
MAX_EXP_CALLS_PER_ROW = 960


def vector(values, size, unit=False, signed=False):
    need(type(values) in (list, tuple) and len(values) == size, "fixed_vector_shape")
    for value in values:
        checked(value)
        if unit:
            need((-G if signed else 0) <= value.lo <= value.hi <= G,
                 "fixed_unit_vector_range")
    return tuple(values)


def matrix(values, rows, columns):
    need(type(values) in (list, tuple) and len(values) == rows, "fixed_matrix_shape")
    return tuple(vector(row, columns) for row in values)


def beta_from_counts(counts):
    need(type(counts) in (list, tuple) and len(counts) == 110
         and all(type(n) is int and 0 <= n <= DEN for n in counts)
         and sum(counts) <= DEN, "complete_nonnegative_110_image_masses")
    # Ten fixed TI groups plus one I mass; native integer sums are separate work.
    combined = [counts[j] + sum(counts[10 + 10*i + j] for i in range(10))
                for j in range(10)]
    need(sum(combined) == sum(counts), "ideal_context_grouping_preserves_mass")
    return tuple(im.Interval.ratio(n, DEN) for n in combined)


def affine(weight, values, bias):
    need(len(weight) == len(values), "affine_fixed_width")
    result = bias
    for coefficient, value in zip(weight, values):
        result = result + coefficient * value
    return checked(result)


def ideal_row(contexts, first_weight, first_bias, second_weight, second_bias,
              skip, target, counts, checkpoint, derivatives=True):
    """Enclose value/gradient at the supplied bias words, not float outputs.

    Required outside this arithmetic component: source and data byte identity,
    finite-word decoding, identical context map, full q+ reconstruction and
    covariance with the saved 96-column reference. All failures propagate.
    """
    need(callable(checkpoint) and type(derivatives) is bool, "ideal_row_mode_and_checkpoint")
    checkpoint()
    contexts = matrix(contexts, 10, 90)
    first_weight = matrix(first_weight, 32, 90)
    first_bias = vector(first_bias, 32)
    second_weight = matrix(second_weight, 64, 32)
    second_bias = vector(second_bias, 64)
    skip = vector(skip, 64)
    target = vector(target, 64, unit=True)
    need(all(t.lo == t.hi for t in target), "exact_f32_target_on_160_grid")
    for row in contexts:
        vector(row[:16], 16, unit=True, signed=True)
        vector(row[16:26], 10, unit=True)
        vector(row[26:], 64, unit=True)
    need(all(contexts[j][16+k].lo == contexts[j][16+k].hi
             == (G if j == k else 0) for j in range(10) for k in range(10)),
         "exact_visible_one_hot_order")
    beta = beta_from_counts(counts)
    omega = tuple(im.ONE + t.times(3) for t in target)
    total = im.total(omega)
    need(total.lo > 0, "positive_exact_target_weight_sum")
    weight = tuple(v / total for v in omega)
    dout, dhidden = [im.ZERO] * 64, [im.ZERO] * 32
    objective = im.ZERO
    for j in range(10):
        checkpoint()
        hidden = tuple(tanh(affine(first_weight[k], contexts[j], first_bias[k]),
                            checkpoint) for k in range(32))
        image = tuple(sigmoid(affine(second_weight[l], hidden,
                                     skip[l] + second_bias[l]), checkpoint)
                      for l in range(64))
        slope = []
        for l in range(64):
            bw = beta[j] * weight[l]
            if derivatives:
                f = loss_derivative(image[l], target[l])
                slope.append(bw * f)
                dout[l] = dout[l] + slope[-1]
            objective = objective + bw * square_unit(image[l] - target[l])
        if derivatives:
            for k in range(32):
                partial = im.ZERO
                for l in range(64):
                    partial = partial + second_weight[l][k] * slope[l]
                dhidden[k] = dhidden[k] + tanh_derivative(hidden[k]) * partial
    checkpoint()
    answer = tuple(checked(v) for v in dout + dhidden) if derivatives else None
    return dict(ideal_value=intersect(objective, 0, G), ideal_gradient=answer,
                context_count=10, coordinate_order=("output_bias64", "hidden_bias32"),
                physical_delta=None, delta_vs_saved_reference=None, B=None,
                machine_rounding_proved=False)
