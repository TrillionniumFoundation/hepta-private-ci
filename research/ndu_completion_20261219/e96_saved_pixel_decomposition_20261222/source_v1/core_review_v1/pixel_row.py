"""Exact pixel cancellation and output-space decomposition of one saved input."""
import struct
from pixel_exact import Q, DEN, need, record, scale, common_exponent

SHAPES = {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
          "actor_0": (10, 3), "actor_1": (10, 10, 3), "actor_2": (10, 3)}
PAIRED = ["h", "text0_logits", "image0_logits", "feature_0", "feature_1"]
for _name in ("physical_p0", "physical_pt", "actor_0", "actor_1"):
    PAIRED += [_name + "_probability", _name + "_counts"]
    if _name.startswith("actor_"):
        PAIRED.append(_name + "_logits")
PAIRED += ["leaf_" + key for key in ("token", "macs", "image_index", "route")]
IMAGE_MAP = [0] * 110 + list(range(11, 111)) + list(range(1, 11))
IMAGE_MAP += [1 + i for i in range(10) for j in range(10)]
LAYOUT = dict(image_index=IMAGE_MAP,
    token=list(range(10)) + list(range(10)) * 20 + list(range(10)) + list(range(10)) * 10,
    macs=[6080] * 10 + [9568] * 100 + [14496] * 100 + [11296] * 10 + [14496] * 100,
    route=[0] * 10 + [1] * 100 + [2] * 100 + [3] * 10 + [4] * 100)


def integers(raw):
    need(type(raw) is bytes and len(raw) % 8 == 0, "whole_i64_words")
    return [v[0] for v in struct.iter_unpack("<q", raw)]


def float_pairs(raw, work, width=64, unit=False):
    size, format_ = (8, "<Q") if width == 64 else (4, "<I")
    need(type(raw) is bytes and len(raw) % size == 0, "whole_IEEE_payload")
    return [work.word(v[0], width, unit) for v in struct.iter_unpack(format_, raw)]


def law(arrays, work):
    counts = {}
    for name, shape in SHAPES.items():
        values, width = integers(arrays[name + "_counts"]), shape[-1]
        expected = 1
        for n in shape:
            expected *= n
        need(len(values) == expected, "complete_count_family")
        need(all(0 <= work.integer(v) <= Q for v in values), "node_count_range")
        need(all(work.total(values[i:i + width]) == Q for i in range(0, len(values), width)),
             "every_node_total_Q")
        counts[name] = values
    p, a, t, b, c, u = (counts[n] for n in
                        ("physical_p0", "actor_0", "physical_pt", "actor_1", "actor_2", "physical_pit"))
    need(all(b[i] == 0 for i in range(1, 300, 3)) and
         all(c[i] == 0 for i in range(2, 30, 3)), "used_action_zero")
    n = [None] * 320
    wi, wt = [], []
    for i in range(10):
        root_t, root_i = work.mul(p[i], a[3*i + 1]), work.mul(p[i], a[3*i + 2])
        n[i] = work.shift(work.mul(p[i], a[3*i]), 104)
        wi.append(work.shift(root_i, 104))
        n[210 + i] = work.shift(work.mul(root_i, c[3*i]), 52)
        for j in range(10):
            ij = 10*i + j
            prefix_t = work.mul(root_t, t[ij])
            n[10 + ij] = work.mul(prefix_t, b[3*ij])
            n[110 + ij] = work.mul(prefix_t, b[3*ij + 2])
            n[220 + ij] = work.mul(work.mul(root_i, c[3*i + 1]), u[ij])
            wt.append(n[110 + ij])
        need(work.add(n[210 + i], work.total(n[220 + 10*i:230 + 10*i])) == wi[-1],
             "I_stop_plus_all_IT_mass_exactly_fixed_prefix")
    need(all(type(v) is int and 0 <= v <= DEN for v in n) and work.total(n) == DEN,
         "complete_320_joint_qplus_law")
    raw = arrays["qplus_numerators_u64"]
    need(len(raw) == 320 * 4 * 8, "four_limbs_per_joint_numerator")
    words = [v[0] for v in struct.iter_unpack("<Q", raw)]
    saved = [work.total(work.shift(words[4*i+j], 64*j) for j in range(4)) for i in range(320)]
    need(saved == n and work.total(wi + wt) <= DEN, "saved_full_law_and_disjoint_image_masses")
    return n, wi + wt


def paired(before, after):
    need(all(before[name] == after[name] for name in PAIRED)
         and before["images"][:64*8] == after["images"][:64*8],
         "all_original_frozen_upstream_byte_equalities")
    for arrays in (before, after):
        for name, values in LAYOUT.items():
            need(arrays["leaf_" + name] == struct.pack("<320q", *values), "fixed_leaf_layout:" + name)
        score = arrays["pixel_error"]
        need(len(score) == 320 * 8, "all_saved_pixel_scores")
        base = score[:8]
        need(all(score[8*i:8*i+8] == base for i in range(110)), "same_STOP_T_pixel_score")
        for i in range(10):
            image_score = score[8*(210+i):8*(211+i)]
            need(all(score[8*(220+10*i+j):8*(221+10*i+j)] == image_score for j in range(10)),
                 "same_I_IT_pixel_score")
    need(before["pixel_error"][:8] == after["pixel_error"][:8], "fixed_base_image_score")


def weighted_images(target, before, after, coefficients, work):
    need(len(target) == 64 and len(before) == len(after) == 111 * 64 and len(coefficients) == 110,
         "complete_111_images_and_110_refined_weights")
    exponent = common_exponent(target + before + after)
    unit = work.shift(1, exponent)
    tv = [scale(v, exponent, work) for v in target]
    weights = [work.add(unit, work.mul(3, value)) for value in tv]
    denominator = work.mul(DEN, work.mul(work.mul(unit, unit), work.total(weights)))
    group = [[0, 0], [0, 0]]
    for b, count in enumerate(coefficients):
        linear, square = 0, 0
        for j in range(64):
            old, new = (scale(image[(b+1)*64+j], exponent, work) for image in (before, after))
            delta, error = work.sub(new, old), work.sub(old, tv[j])
            linear = work.add(linear, work.mul(work.mul(2, weights[j]), work.mul(error, delta)))
            square = work.add(square, work.mul(weights[j], work.mul(delta, delta)))
        at = 0 if b < 10 else 1
        group[at][0] = work.add(group[at][0], work.mul(count, linear))
        group[at][1] = work.add(group[at][1], work.mul(count, square))
    need(all(g[1] >= 0 for g in group), "nonnegative_I_and_TI_square")
    return {name: work.frac(group[g][j], denominator)
            for g, prefix in enumerate(("I", "TI")) for j, suffix in enumerate(("linear", "square"))
            for name in (prefix + "_" + suffix,)}, exponent


def predicted(raw, steps, work):
    values = float_pairs(raw, work)
    need(len(values) == len(steps) == 96, "same_full_96_pixel_gradient")
    step_pairs = []
    for value in steps:
        den = value.denominator
        need(den & (den - 1) == 0 and den.bit_length() - 1 <= 1074, "actual_F64_step_is_dyadic")
        step_pairs.append((value.numerator, -(den.bit_length() - 1)))
    eg, es = common_exponent(values), common_exponent(step_pairs)
    total = work.total(work.mul(scale(a, eg, work), scale(b, es, work))
                       for a, b in zip(values, step_pairs))
    return work.frac(total, work.shift(1, eg + es))


def decompose(before, after, target_raw, gradient_raw, steps, work):
    paired(before, after)
    old_n, old_weights = law(before, work)
    new_n, new_weights = law(after, work)
    need(old_weights == new_weights, "all_110_image_coefficients_identical")
    old_scores = float_pairs(before["pixel_error"], work, unit=True)
    new_scores = float_pairs(after["pixel_error"], work, unit=True)
    exponent = common_exponent(old_scores + new_scores)
    old_s = [scale(v, exponent, work) for v in old_scores]
    new_s = [scale(v, exponent, work) for v in new_scores]
    old_sum = work.total(work.mul(n, s) for n, s in zip(old_n, old_s))
    new_sum = work.total(work.mul(n, s) for n, s in zip(new_n, new_s))
    delta_n = work.sub(new_sum, old_sum)
    indices = list(range(210, 220)) + list(range(110, 210))
    reduced_n = work.total(work.mul(n, work.sub(new_s[i], old_s[i]))
                           for n, i in zip(old_weights, indices))
    need(delta_n == reduced_n, "exact_full_law_pixel_cancellation_residual_zero")
    denominator = work.shift(DEN, exponent)
    old_mean, new_mean, actual_delta = (work.frac(v, denominator) for v in (old_sum, new_sum, delta_n))
    target = float_pairs(target_raw, work, width=32, unit=True)
    old_images = float_pairs(before["images"], work, unit=True)
    new_images = float_pairs(after["images"], work, unit=True)
    terms, image_exponent = weighted_images(target, old_images, new_images, old_weights, work)
    linear = work.fop("add", terms["I_linear"], terms["TI_linear"])
    square = work.fop("add", terms["I_square"], terms["TI_square"])
    score_residual = work.fop("sub", work.fop("sub", actual_delta, linear), square)
    reference = predicted(gradient_raw, steps, work)
    mismatch = work.fop("sub", linear, reference)
    gap = work.fop("sub", actual_delta, reference)
    rebuilt = work.fop("add", work.fop("add", mismatch, square), score_residual)
    need(rebuilt == gap, "exact_reference_gap_decomposition_identity")
    exact = dict(before=old_mean, after=new_mean, actual_delta=actual_delta,
        image_linear=linear, image_square=square, score_residual=score_residual,
        reference_prediction=reference, image_linear_minus_reference=mismatch,
        actual_minus_reference=gap, **terms)
    return exact, dict(common_image_exponent=image_exponent, common_score_exponent=exponent,
        full_320_saved_laws_reconstructed=True, cancellation_residual_zero=True,
        reference_gap_identity_zero=True, image_square_nonnegative=True,
        parameter_curvature_or_AD_error_identified=False)
