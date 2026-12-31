"""Exact arithmetic over pinned saved scalars; no model, root, or sqrt call."""
from fractions import Fraction as Q
import math
import struct

ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")
SPLITS = ("validation", "test")
BETA = Q.from_float(0.1)
H_A = Q.from_float(1.02)  # Original host-formed (1.0 + 1.0 * 0.02).
H_LAM = Q.from_float(0.005)
LO, HI = Q(-9, 4), Q(-1, 4)


def lift(x):
    if type(x) is not float or not math.isfinite(x):
        raise ValueError("a saved continuation/MSE must be a finite binary64")
    return Q.from_float(x)


def rat(x):
    x = Q(x)
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def word(x):
    return struct.pack(">d", x).hex()


def scalar(x):
    return {"binary64_word": word(x), "exact": rat(lift(x))}


def mean(xs):
    return sum(xs, Q(0)) / len(xs)


def variance(xs):
    mu = mean(xs)
    return mean([(x - mu) ** 2 for x in xs])


def mixture_diagnostic(xs):
    if len(xs) != 128:
        raise ValueError("fixed image64/speech64 order required")
    im, sp = xs[:64], xs[64:]
    m_im, m_sp = mean(im), mean(sp)
    within = (variance(im) + variance(sp)) / 2
    between = (m_im - m_sp) ** 2 / 4
    total = variance(xs)
    if within + between != total:
        raise ArithmeticError("exact total-variance identity failed")
    return {
        "kind": "task_mixture_not_same_context_joint_output_risk",
        "image_mean": rat(m_im), "speech_mean": rat(m_sp),
        "within": rat(within), "between": rat(between), "total": rat(total),
        "between_fraction": None if total == 0 else rat(between / total),
    }


class Checks:
    def __init__(self):
        self.counts = {}

    def need(self, flag, category, identity):
        self.counts[category] = self.counts.get(category, 0) + 1
        if not flag:
            raise AssertionError(category + ": " + identity)


def qualify_saved(result):
    c = Checks()
    c.need(result["schema"] == "hepta.global-ndu-training-round.v1",
           "original_report", "schema")
    c.need(result["status"] == "PASSED_FUNCTIONAL_UPDATE"
           and result["passed"] is True and result["execution_complete"] is True,
           "original_report", "recorded functional result")
    c.need(result["heldout_kind"] == "development_heldout",
           "original_report", "development scope")
    c.need(result["native_calls"] == 0
           and result["simultaneous_multimodal_semantic_claim"] is False
           and result["whole_network_global_optimum_claim"] is False,
           "original_report", "scope flags")
    c.need(tuple(a["arm"] for a in result["arms"]) == ARMS,
           "original_report", "fixed arm order")
    c.need(result["recorded_accepted_updates"] == 24,
           "original_report", "recorded updates")
    c.need(sum(len(u["trials"]) for a in result["arms"]
               for u in a["updates"]) == 72,
           "original_report", "recorded trials")
    c.need(result["actual_work"]["model_backward_completed"] == 384,
           "original_report", "recorded backward count")
    c.need(H_A - H_LAM > 0 and H_LAM >= 0 and BETA > 0,
           "analytic_precondition", "increasing H and positive beta")
    c.need(1 - BETA * (HI - LO) > 0,
           "analytic_precondition", "whole global box monotonicity")
    # logcosh(u) <= |u|; sqrt(1+v)-1 <= v/2; Popoviciu on width 2.
    f_global_low = LO - BETA * (HI - LO) ** 2 / 8
    h_minus4_upper = -4 * (H_A - H_LAM)
    c.need(h_minus4_upper < f_global_low and HI < 0,
           "analytic_precondition", "exact roots lie strictly between -4 and 0")
    rows, mappings = [], []
    for ai, arm in enumerate(result["arms"]):
        for split in SPLITS:
            label = arm["arm"] + "/" + split
            endpoint = arm["final"][split]
            baseline_hits = [(i, b) for i, b in enumerate(result["baselines"]["rows"])
                             if b["name"] == "mean_image_silence" and b["split"] == split]
            c.need(len(baseline_hits) == 1, "case_structure", label + "/baseline")
            bi, baseline = baseline_hits[0]
            c.need(endpoint["heldout_kind"] == "development_heldout"
                   and endpoint["used_for_step_selection"] is False,
                   "case_structure", label + "/scope")
            common = endpoint["common_ndu_objective"]
            c.need(common["atoms"] == 128 and lift(common["beta"]) == BETA
                   and common["fixed_task_probability_image"] == 0.5
                   and common["fixed_task_probability_speech"] == 0.5,
                   "case_structure", label + "/common profile")
            y0 = endpoint["content"]["continuation"]
            by = baseline["content"]["continuation"]
            ms0 = endpoint["content"]["speech"]["per_example_mse"]
            ms1 = baseline["content"]["speech"]["per_example_mse"]
            c.need(len(y0) == len(by) == 128 and len(ms0) == len(ms1) == 64,
                   "case_structure", label + "/array lengths")
            y1 = y0[:64] + by[64:]
            f0, f1 = list(map(lift, y0)), list(map(lift, y1))
            delta = [new - old for old, new in zip(f0, f1)]
            for i, (old, new, change) in enumerate(zip(y0, y1, delta)):
                baseptr = f"/arms/{ai}/final/{split}/content/continuation/{i}"
                newptr = (baseptr if i < 64 else
                          f"/baselines/rows/{bi}/content/continuation/{i}")
                c.need(LO <= f0[i] <= HI and LO <= f1[i] <= HI,
                       "support", label + "/" + str(i))
                c.need(change == 0 if i < 64 else change > 0,
                       "continuation_order", label + "/" + str(i))
                m = {"case": label, "atom": i, "old_pointer": baseptr,
                     "replacement_pointer": newptr, "old": scalar(old),
                     "replacement": scalar(new), "delta": rat(change),
                     "modality": "image" if i < 64 else "speech"}
                if i >= 64:
                    j = i - 64
                    old_mse, new_mse = lift(ms0[j]), lift(ms1[j])
                    c.need(old_mse > new_mse >= 0,
                           "speech_mse_order", label + "/" + str(j))
                    m.update(old_mse_pointer=
                        f"/arms/{ai}/final/{split}/content/speech/per_example_mse/{j}",
                        replacement_mse_pointer=
                        f"/baselines/rows/{bi}/content/speech/per_example_mse/{j}",
                        old_mse=scalar(ms0[j]), replacement_mse=scalar(ms1[j]),
                        mse_reduction=rat(old_mse - new_mse))
                mappings.append(m)
            lower, upper = min(f0 + f1), max(f0 + f1)
            width = upper - lower
            monotone = 1 - BETA * width
            mean_change = mean(delta)
            f_gain_lower = monotone * mean_change
            u_gain_lower = f_gain_lower / H_A
            c.need(0 <= width <= 2 and monotone > 0 and mean_change > 0
                   and f_gain_lower > 0 and u_gain_lower > 0,
                   "strict_bounds", label)
            c.need(variance(f0) <= width ** 2 / 4
                   and variance(f1) <= width ** 2 / 4,
                   "strict_bounds", label + "/endpoint Popoviciu")
            c.need(all(v >= 0 for v in delta) and sum(v > 0 for v in delta) == 64,
                   "strict_bounds", label + "/strict atom count")
            rows.append({
                "case": label, "arm_index": ai, "baseline_index": bi,
                "equal_image_atoms": 64, "strict_speech_atoms": 64,
                "common_convex_box": {"lower": rat(lower), "upper": rat(upper)},
                "width": rat(width), "coordinate_factor_lower": rat(monotone),
                "per_coordinate_derivative_lower": rat(monotone / 128),
                "mean_continuation_gain": rat(mean_change),
                "F_gain_lower": rat(f_gain_lower),
                "U_gain_lower": rat(u_gain_lower),
                "coarse_F_gain_lower": rat((1 - 2 * BETA) * mean_change),
                "mean_speech_mse_reduction":
                    rat(mean(list(map(lift, ms0))) - mean(list(map(lift, ms1)))),
                "old_mixture_diagnostic": mixture_diagnostic(f0),
                "replacement_mixture_diagnostic": mixture_diagnostic(f1),
                "not_a_new_machine_policy_execution": True,
            })
    c.need(len(rows) == 8 and len(mappings) == 1024,
           "complete_menu", "eight groups, every original/replacement atom")
    return {
        "cases": rows, "checks_by_category": c.counts,
        "checks": sum(c.counts.values()), "failed": 0,
        "constants": {"beta": rat(BETA), "h_a": rat(H_A),
                      "h_lambda": rat(H_LAM), "delta": rat(1), "rate": rat(0),
                      "global_F_lower": rat(f_global_low),
                      "H_minus4_upper": rat(h_minus4_upper),
                      "H_derivative_upper_on_negative_roots": rat(H_A)},
        "proof_scope": "exact real lift of saved scalar leaves, not new machine results",
        "new_work": {"model_forward": 0, "model_backward": 0, "training": 0,
                     "native": 0, "sqrt": 0, "scalar_roots": 0, "provider": 0},
    }, mappings
