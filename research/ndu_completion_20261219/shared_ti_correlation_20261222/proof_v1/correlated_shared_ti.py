"""Fixed saved-data algebra. No model, RNG, exp/log, file I/O or process owner."""
from fractions import Fraction as F
import hashlib
import json

STUDY_BYTES = 2297708
STUDY_SHA256 = "3c06c5eee9a548eea1db38c5e50125b08404c9e894ae89e21b740c5415cdc1a8"
D = 1 << 208
FEE_N, FEE_D = 5902958103587057, 1 << 70
EXPECTED_MASS = (
    5472493867105912546155548930590036123617194569671954,
    2467406561774519912768068741578197685025311849899918,
)
SCOPE_KEYS = frozenset(("input", "target", "label", "law", "reward_profile",
                        "eta", "fee", "cost_profile", "atoms"))


def need(ok, name):
    if not ok:
        raise ValueError(name)


def record(value):
    return dict(n=str(value.numerator), d=str(value.denominator))


def support2(values):
    need(type(values) in (tuple, list) and len(values) == 2
         and all(type(v) is F for v in values), "two_exact_values")
    return F(511, 1024) * sum(values) + F(1, 512) * max(values)


def atom_rows(rows, count):
    need(type(rows) in (tuple, list) and len(rows) == count, "complete_atoms")
    answer, mass = [], F(0)
    for index, row in enumerate(rows):
        need(type(row) in (tuple, list) and len(row) == 5
             and all(type(v) is int and abs(v).bit_length() <= 3584 for v in row),
             "bounded_integer_atom")
        key, n, d, an, ad = row
        need(key == index and n > 0 and d > 0 and ad > 0, "ordered_positive_atoms")
        p = F(n, d)
        answer.append((p, F(an, ad)))
        mass += p
        need(max(abs(mass.numerator).bit_length(), mass.denominator.bit_length()) <= 8192,
             "sum_integer_cap")
    need(mass == 1, "complete_probability_one")
    return answer


def equal_reward_atoms(a_scope, b_scope, a, b):
    """Sufficient criterion. The caller authenticates scope and complete atoms.
    False means not proved, not proof of unequal moments. No interval input.
    """
    need(type(a_scope) is dict and type(b_scope) is dict
         and set(a_scope) == set(b_scope) == SCOPE_KEYS, "complete_scope")
    need(a_scope == b_scope, "same_scope")
    count = a_scope["atoms"]
    need(type(count) is int and 1 <= count <= 320, "bounded_complete_atoms")
    return atom_rows(a, count) == atom_rows(b, count)


def hx(text):
    need(type(text) is str and 0 < len(text) <= 900, "bounded_hex")
    n = int(text, 16)
    need(hex(n) == text and abs(n).bit_length() <= 3584, "canonical_hex")
    return n


def ratio(row):
    n, d = hx(row["numerator_hex"]), hx(row["denominator_hex"])
    need(d > 0, "positive_denominator")
    return F(n, d)


def analyze_fixed_study(raw):
    """Only one published actual is accepted; source hypotheses are in PROOF_ZH.
    This does not rescan old canonical-law leaves or execute the producer.
    """
    need(type(raw) is bytes and len(raw) == STUDY_BYTES
         and hashlib.sha256(raw).hexdigest() == STUDY_SHA256, "fixed_actual_STUDY")
    study = json.loads(raw)
    need(study["passed"] is True and study["completed"] is True
         and study["first_error"] is None and study["final_errors"] == []
         and len(study["groups"]) == 2, "complete_fixed_study")
    groups, tau = [], []
    for index, group in enumerate(study["groups"]):
        identity, label = ((1059, 0), (205, 2))[index]
        rows, alternatives = group["scores"], group["score_work"]["alternative_scores"]
        need(group["index"] == index and group["identity"] == identity
             and len(rows) == 9 and len(alternatives) == 20, "fixed_shapes")
        pd, values = hx(rows[4]["pixel_denominator_hex"]), {}
        need(pd > 0 and all(r["label"] == label for r in rows), "fixed_target_label")
        for number, row in enumerate(alternatives):
            token, source = number // 2, ("initial_baseline", "full_root600")[number % 2]
            p, q, arg = (hx(row[k]) for k in
                        ("pixel_numerator_hex", "quality_numerator_hex", "argument_numerator_hex"))
            need((row["token"], row["source"]) == (token, source)
                 and row["observed_linear_mac"] == 14496 and 0 <= p <= pd
                 and q == (pd - p if token == label else 0)
                 and arg == -5 * (FEE_D * q - FEE_N * 14496 * pd), "exact_reward_formula")
            values[(token, source)] = F(q, pd)
        conditional = values[(label, "initial_baseline")] - values[(label, "full_root600")]
        need(conditional != 0, "nonzero_conditional_difference")
        aggregate = ratio(rows[0]["expectations"]["quality"]) - ratio(rows[6]["expectations"]["quality"])
        coefficient = aggregate / conditional
        need(coefficient == F(EXPECTED_MASS[index], D), "rare_coefficient")
        tau.append(coefficient)
        groups.append(dict(index=index, identity=identity, label=label,
            coefficient=record(coefficient), conditional_quality_difference=record(conditional),
            aggregate_quality_difference=record(aggregate),
            correlated_columns=[3, 4, 5], moment_difference="0/1",
            same_mu_ratio="1/1", CE_gain="0/1"))
    pixels = []
    for column in (3, 5):
        values = [ratio(g["scores"][column]["expectations"]["pixel"]) -
                  ratio(g["scores"][4]["expectations"]["pixel"]) for g in study["groups"]]
        h = support2(values)
        pixels.append(dict(column=column, support=record(h),
                           four_local_gates=(h <= 0), strict_NDU_improvement=False))
    return dict(groups=groups, pixels=pixels, uniform_quality_capacity=record(sum(tau) / 2),
        worst_same_mu_quality_capacity=record(support2(tau)),
        equality_basis="fixed same-atom producer and exact reward; not interval overlap",
        direct_old_count_sum_recomputed=False, modified_original_outputs=False,
        model_calls=0, exp_calls=0, log_calls=0, full_domain_or_physical_certificate=None)
