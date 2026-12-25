"""Thirty-two predeclared synthetic bridge cases; no saved scientific input."""
from fractions import Fraction as F
import interval_math as im
import certified_activations as ca
import pixel_ideal_gradient as pg
import paired_ideal_increment as pi
import bridge_bounds as bb
from saved_error_budget import need, record

G, Z, O = ca.G, im.ZERO, im.ONE


class PlannedCallback(RuntimeError):
    pass


def point(n, d=1):
    need(G % d == 0, "fixture_exact_grid_denominator")
    return im.Interval(n*(G//d), n*(G//d))


def equal(value, n, d=1):
    wanted = n*(G//d)
    need(value.lo == value.hi == wanted, "independent_exact_grid_oracle")


def zero_inputs():
    contexts = [[Z]*16+[O if k == j else Z for k in range(10)]+[Z]*64 for j in range(10)]
    return [contexts, [[Z]*90 for _ in range(32)], [Z]*32,
            [[Z]*32 for _ in range(64)], [Z]*64, [Z]*64, [Z]*64,
            [pg.DEN]+[0]*109]


def states(hidden=Z, image=None):
    image = point(1, 2) if image is None else image
    return [[hidden]*32 for _ in range(10)], [[image]*64 for _ in range(10)]


def scalar_record(value):
    return value.record()


def run_case(name, work, checkpoint):
    a = zero_inputs()
    if name == "A01_sigmoid_zero":
        v = ca.sigmoid(Z, checkpoint); equal(v, 1, 2)
        return v.record()
    if name in ("A02_negative_tail", "A03_positive_tail", "A04_full_tail_span"):
        x = {"A02_negative_tail":im.Interval(-ca.CUT, -ca.CUT),
             "A03_positive_tail":im.Interval(ca.CUT, ca.CUT),
             "A04_full_tail_span":im.Interval(-ca.CUT, ca.CUT)}[name]
        v = ca.sigmoid(x, checkpoint)
        expected = {"A02_negative_tail":(0, 1), "A03_positive_tail":(G-1, G),
                    "A04_full_tail_span":(0, G)}[name]
        need((v.lo, v.hi) == expected, "proved_tail_oracle")
        return v.record()
    if name == "A05_sigmoid_half":
        v = ca.sigmoid(point(1, 2), checkpoint)
        need(5*v.lo > 3*G and 3*v.hi < 2*G, "three_fifths_sigmoid_half_two_thirds")
        return v.record()
    if name == "A06_tanh_zero":
        v = ca.tanh(Z, checkpoint); equal(v, 0)
        return v.record()
    if name == "A07_tanh_one_sixteenth":
        v = ca.tanh(point(1, 16), checkpoint)
        need(32*v.lo > G and 16*v.hi < G, "one_32_tanh_one_16_one_16")
        return v.record()
    if name in ("A08_loss_target_zero", "A09_loss_target_one"):
        target = Z if name == "A08_loss_target_zero" else O
        v = ca.loss_derivative(point(1, 2), target)
        equal(v, 1 if target is Z else -1, 4)
        return v.record()
    if name in ("A10_full_ideal_gradient", "A11_full_ideal_value"):
        gradients = name == "A10_full_ideal_gradient"
        out = pg.ideal_row(*a, checkpoint, derivatives=gradients)
        equal(out["ideal_value"], 1, 4)
        if gradients:
            need(len(out["ideal_gradient"]) == 96, "complete_gradient_oracle")
            for v in out["ideal_gradient"][:64]: equal(v, 1, 256)
            for v in out["ideal_gradient"][64:]: equal(v, 0)
        else:
            need(out["ideal_gradient"] is None, "explicit_value_only_oracle")
        need(out["B"] is None and out["physical_delta"] is None
             and out["machine_rounding_proved"] is False, "no_physical_claim")
        return dict(value=out["ideal_value"].record(), gradient=None if not gradients
                    else [v.record() for v in out["ideal_gradient"]])
    if name == "A12_baseline_then_zero_pair":
        h, y = pi.baseline_states(*a[:6], checkpoint)
        for row in h:
            for v in row: equal(v, 0)
        for row in y:
            for v in row: equal(v, 1, 2)
        out = pi.paired_increment(h, y, a[3], a[6], a[7], [Z]*96, checkpoint)
    elif name == "A13_wide_baseline_zero_pair":
        h, y = states(im.Interval(-G//2, G//2), im.Interval(G//4, 3*G//4))
        out = pi.paired_increment(h, y, a[3], a[6], a[7], [Z]*96, checkpoint)
    elif name == "A14_positive_output_pair":
        h, y = states()
        out = pi.paired_increment(h, y, a[3], a[6], a[7],
                                  [point(1, 16)]*64+[Z]*32, checkpoint)
        equal(out["ideal_directional"], 1, 64)
        need(128*out["ideal_increment"].lo > G and 32*out["ideal_increment"].hi < G,
             "positive_pair_independent_rational_bracket")
        for row in out["ideal_image_deltas"]:
            for v in row:
                need(v.lo > 0 and 64*v.hi < G, "sigmoid_positive_one_16_increment")
        return {k:out[k].record() for k in
                ("ideal_increment", "ideal_directional", "ideal_Taylor_remainder")}
    elif name == "A15_machine_pair_identity":
        out = pi.machine_increment_residual([[point(1, 4)]*64 for _ in range(10)],
            [[point(1, 16)]*64 for _ in range(10)],
            [[point(1, 2)]*64 for _ in range(110)],
            [[point(1, 8)]*64 for _ in range(110)], a[6], a[7], Z, checkpoint)
        equal(out["machine_minus_ideal_increment"], 27, 256)
        need(out["future_machine_error_bound"] is None and out["endpoint_acceptance"] is None,
             "saved_point_is_not_future_bound")
        return dict(value=out["machine_minus_ideal_increment"].record(), future_B=None)
    elif name == "A16_signed_gradient_error":
        zero, saved = work.ratio(0), work.ratio(1, 8)
        ref, grad = (saved,)+(zero,)*95, (point(1, 4),)+(Z,)*95
        answers = []
        for sign in (1, -1):
            direction = (work.ratio(sign, 2),)+(zero,)*95
            row = bb.linear_error_bounds(grad, ref, direction, work)
            need(row["delta_l1_upper"] == record(F(1, 8))
                 and row["signed_linear_error_upper"] == record(F(sign, 16)),
                 "signed_gradient_manual_oracle")
            answers.append(row)
        return answers
    elif name == "A17_pointwise_residual":
        out = bb.point_residual(work.ratio(1, 8), point(1, 4), point(5, 16), work)
        need(out["residual_increment"] == dict(lo=record(F(1, 16)), hi=record(F(1, 16)))
             and out["future_machine_bound"] is None, "pointwise_residual_manual_oracle")
        return out
    elif name in ("A18_sufficient_pixel_bound", "A19_insufficient_pixel_bound"):
        good = name == "A18_sufficient_pixel_bound"
        values = [work.ratio(-1, 8), work.ratio(1, 32 if good else 16),
                  work.ratio(1, 64 if good else 16), work.ratio(1, 64)]
        out = bb.certified_pixel_upper(*values, work)
        need(out["pixel_increment_upper"] == record(F(-1, 16) if good else F(1, 64))
             and out["sufficient_pixel_nonincrease"] is good
             and out["nine_gate_acceptance"] is None, "four_term_manual_oracle")
        return out
    elif name == "A20_input_bit_boundaries":
        v = ca.sigmoid(im.Interval(1 << 4095, 1 << 4095), checkpoint)
        h = ca.tanh(im.Interval(1 << 4094, 1 << 4094), checkpoint)
        need((v.lo, v.hi) == (G-1, G) and (h.lo, h.hi) == (G-2, G),
             "4096_4095_input_bits_accepted")
        return dict(sigmoid=v.record(), tanh=h.record())
    elif name == "R01_wrong_interval_type":
        return ca.sigmoid(F(0), checkpoint)
    elif name == "R02_sigmoid_4097_bits":
        return ca.sigmoid(im.Interval(1 << 4096, 1 << 4096), checkpoint)
    elif name == "R03_tanh_4096_bits":
        return ca.tanh(im.Interval(1 << 4095, 1 << 4095), checkpoint)
    elif name == "R04_uncertain_target":
        return ca.loss_derivative(point(1, 2), im.Interval(0, 1))
    elif name == "R05_wrong_visible_onehot":
        a[0][0][17] = O
        return pg.ideal_row(*a, checkpoint)
    elif name == "R06_excess_mass":
        return pg.beta_from_counts([pg.DEN+1]+[0]*109)
    elif name == "R07_outside_actual_radius":
        h, y = states()
        return pi.paired_increment(h, y, a[3], a[6], a[7],
                                   [im.Interval(pi.R+1, pi.R+1)]+[Z]*95, checkpoint)
    elif name == "R08_denominator_unresolved":
        h, y = states(Z, im.Interval(0, G))
        a[3][0][0] = point(1 << 20)
        return pi.paired_increment(h, y, a[3], a[6], a[7],
                                   [Z]*64+[point(1, 16)]+[Z]*31, checkpoint)
    elif name == "R09_non_dyadic_reference":
        zero, bad = work.ratio(0), work.ratio(1, 3)
        return bb.linear_error_bounds([Z]*96, [bad]+[zero]*95, [zero]*96, work)
    elif name == "R10_Fraction_16385_bits":
        value = work.ratio(1 << 8192)
        return work.mul(value, value)
    elif name == "R11_reduced_Work_cap":
        zero = work.ratio(0)
        return work.add(zero, zero)
    elif name == "R12_planned_callback":
        calls = [0]
        def interrupted():
            checkpoint()
            calls[0] += 1
            if calls[0] == 2:
                raise PlannedCallback("planned_after_nonzero_activation")
        return ca.sigmoid(point(1, 2), interrupted)
    else:
        raise ValueError("unknown_predeclared_bridge_case")
    for key in ("ideal_increment", "ideal_directional", "ideal_Taylor_remainder"):
        equal(out[key], 0)
    for row in out["ideal_image_deltas"]:
        for value in row: equal(value, 0)
    need(out["future_step_scope"] is None and out["machine_B"] is None,
         "zero_pair_does_not_certify_future_machine")
    return {key:out[key].record() for key in
            ("ideal_increment", "ideal_directional", "ideal_Taylor_remainder")}
