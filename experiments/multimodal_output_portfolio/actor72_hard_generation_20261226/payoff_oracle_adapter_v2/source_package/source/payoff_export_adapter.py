"""Exact projection of one readonly hard-payoff export; no scientific evaluator.

The caller, not this pure converter, authenticates actual provenance.  The
default output cannot enter the oracle until a separate root admission is
verified.  The original G remains FAILED even after that new admission.
"""
from fractions import Fraction
import re

EXPORT_SCHEMA = "ndu.actor72.saved-payoff-export.failed-original-postreadback.v1"
ORACLE_SCHEMA = "ndu.hard-payoff.finite-relaxation.v1:input"
CONTEXTS = ("original-bank-train-8", "original-bank-train-9")
PATHS = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1)) + tuple(
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1)
    for b in (1, 2) for t in (-1, 1))
INNOVATIONS = tuple((p, a) for p in PATHS if len(p) < 2 for a in (1, 2))
EXTRA_WORD = "3f589374bc6a7efa"
LAW = "p is an exact saved F64 value, minus is its real complement; this is not original F64 log-mass evaluation"
MINUS = "exact real complement for a later explicit-law diagnostic, not original np.log law"


def exact_q(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("Exact rational record")
    a, b = value["numerator"], value["denominator"]
    if (type(a) is not str or type(b) is not str or len(a) > 1235 or len(b) > 1235
            or re.fullmatch(r"-?(0|[1-9][0-9]*)", a) is None
            or re.fullmatch(r"[1-9][0-9]*", b) is None):
        raise ValueError("Bounded canonical decimal numerator and positive denominator")
    q = Fraction(int(a), int(b))
    if max(q.numerator.bit_length(), q.denominator.bit_length()) > 4096:
        raise ValueError("Fixed exact-rational bit bound")
    if (a, b) != (str(q.numerator), str(q.denominator)):
        raise ValueError("Reduced rational words required")
    return q


def q_json(q):
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}


def f64_fraction(word):
    """Decode bits without using a platform float or a transcendental."""
    if type(word) is not str or re.fullmatch(r"[0-9a-f]{16}", word) is None:
        raise ValueError("One exact canonical big-endian F64 word")
    bits = int(word, 16)
    exponent, fraction = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("Finite retained F64 required")
    significand = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = Fraction(significand << power, 1) if power >= 0 else Fraction(significand, 1 << -power)
    return -value if bits >> 63 else value


def path_value(raw):
    if type(raw) is not list or len(raw) > 2:
        raise ValueError("Finite tuple-path encoding")
    out = []
    for pair in raw:
        if (type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int
                or type(pair[1]) is not int or pair[0] not in (1, 2) or pair[1] not in (-1, 1)):
            raise ValueError("Exact action/sign path")
        out.append(tuple(pair))
    return tuple(out)


def project_saved_payoff(value, *, provenance, admission="pending_root"):
    if admission not in ("pending_root", "synthetic", "root_admitted_readonly"):
        raise ValueError("Explicit independent admission role")
    if type(provenance) is not dict:
        raise ValueError("Explicit source provenance record")
    expected = {"schema", "source_kind", "original_G_status", "original_G_exit_code",
        "direct_oracle_or_C_authorization", "exact_arithmetic_only",
        "new_exp_log_Bellman_or_optimization_calls", "event_law_scope", "rows"}
    if (type(value) is not dict or set(value) != expected or value["schema"] != EXPORT_SCHEMA
            or value["source_kind"] != "retained_failed_G_outputs_pending_root_composed_admission"
            or value["original_G_status"] != "FAILED" or type(value["original_G_exit_code"]) is not int
            or value["original_G_exit_code"] != 1 or value["direct_oracle_or_C_authorization"] is not False
            or value["exact_arithmetic_only"] is not True
            or type(value["new_exp_log_Bellman_or_optimization_calls"]) is not int
            or value["new_exp_log_Bellman_or_optimization_calls"] != 0
            or value["event_law_scope"] != LAW or type(value["rows"]) is not list or len(value["rows"]) != 2):
        raise ValueError("Complete failed-original readonly export, without relabeling")
    result_rows = []
    for context, row in zip(CONTEXTS, value["rows"]):
        if (type(row) is not dict or set(row) != {"context_id", "terminals", "innovations",
                "static_external_net_reward", "extra_root_fee_exact", "extra_root_fee_original_word"}
                or row["context_id"] != context):
            raise ValueError("Frozen two-context order and complete row")
        extra = exact_q(row["extra_root_fee_exact"])
        if (row["extra_root_fee_original_word"] != {"f64_be": EXTRA_WORD,
                "python_hex": "0x1.89374bc6a7efap-10"} or extra != f64_fraction(EXTRA_WORD)):
            raise ValueError("One actual root fee word, never a nominal or doubled fee")
        static = exact_q(row["static_external_net_reward"])
        if not -2 <= static <= 1:
            raise ValueError("Declared static exact net-payoff range")
        if type(row["terminals"]) is not list or len(row["terminals"]) != 21:
            raise ValueError("All 21 stopping nodes")
        net = {}
        for entry in row["terminals"]:
            if type(entry) is not dict or set(entry) != {"path", "external_net_reward"}:
                raise ValueError("Exact terminal payoff entry")
            p = path_value(entry["path"])
            q = exact_q(entry["external_net_reward"])
            if p in net or not -2 <= q <= 1:
                raise ValueError("Unique bounded terminal net payoff")
            net[p] = q
        if set(net) != set(PATHS):
            raise ValueError("Complete canonical stopping tree")
        if type(row["innovations"]) is not list or len(row["innovations"]) != 10:
            raise ValueError("All ten conditional event laws")
        plus = {}
        for entry in row["innovations"]:
            if (type(entry) is not dict or set(entry) != {"path", "action", "p_plus_f64_be",
                    "p_plus_exact", "minus_mass_scope"} or type(entry["action"]) is not int
                    or entry["action"] not in (1, 2) or entry["minus_mass_scope"] != MINUS):
                raise ValueError("Exact conditional event-law entry")
            key = path_value(entry["path"]), entry["action"]
            p = f64_fraction(entry["p_plus_f64_be"])
            if key in plus or p != exact_q(entry["p_plus_exact"]) or not Fraction(1, 16) <= p <= Fraction(15, 16):
                raise ValueError("Unique supported F64 p and exact saved value agree")
            plus[key] = entry["p_plus_f64_be"]
        if set(plus) != set(INNOVATIONS):
            raise ValueError("Five active nodes times two event laws")
        result_rows.append({"context_id": context,
            "terminals": [{"path": [list(x) for x in p], "external_net_reward": q_json(net[p])} for p in PATHS],
            "innovations": [{"path": [list(x) for x in p], "action": a,
                             "probability_plus_f64_be": plus[p, a]} for p, a in INNOVATIONS],
            "static_external_net_reward": q_json(static), "extra_root_fee_exact": q_json(extra)})
    kind = {"pending_root": "retained_actual_pending_root_composed_admission",
            "synthetic": "synthetic_verification",
            "root_admitted_readonly": "admitted_actual_hard_generation"}[admission]
    return {"schema": ORACLE_SCHEMA, "source_kind": kind, "rows": result_rows,
        "provenance": provenance,
        "scope": {"original_G_status": "FAILED", "original_G_relabelled_success": False,
            "admitted_source_means": "retained hard outputs after independent completed readonly audit, not successful original G",
            "node_net_includes_all_old_path_fees": True, "extra_fee_subtracted_once_by_oracle": True,
            "law": "saved F64 p interpreted as exact real plus; minus is exactly 1-p",
            "original_F64_log_mass_reproduction": False, "recursive_C0_NDU_evaluated": False,
            "new_generation_target_codec_native_gradient_calls": 0,
            "shared_actor_attainment_or_adoption": False}}
