"""Fixed terminal gate predicates; diagnostic rows are not arguments."""
import math

REQUIRED_INTEGRITY = (
    "parent_raw_bytes_unchanged", "parent_file_unchanged",
    "frozen_source_unchanged", "cache_bytes_unchanged",
    "upstream_bytes_unchanged", "saved_bytes_readback",
    "parent_streams_match", "upstream_numerical_accepted")


def numerical(observed, threshold, relation):
    value = float(observed)
    finite = math.isfinite(value)
    passed = finite and ((value <= threshold) if relation == "<=" else
                         (value >= threshold) if relation == ">=" else
                         (value == threshold))
    return {"observed": value if finite else None,
            "observed_nonfinite": None if finite else repr(value),
            "threshold": threshold, "relation": relation, "passed": bool(passed)}


def qualify(replays, protocol, integrity):
    if set(integrity) != set(REQUIRED_INTEGRITY):
        raise ValueError("exact integrity gate coverage")
    checks = {}
    for mode in protocol["modes"]:
        target = replays[mode["name"]]["target"]
        protection = replays[mode["name"]]["protection"]
        fit = replays[mode["name"]]["fit"]
        checks[mode["name"]] = {
            "target_rows": numerical(target["rows"], 8, "=="),
            "protection_rows": numerical(protection["rows"], 32, "=="),
            "fit_rows": numerical(fit["rows"], 256, "=="),
            "fit_articles": numerical(fit["articles"], 128, "=="),
            "protected_max_logit_change": numerical(
                protection["max_abs_logit_change"], mode["max_protected_change"], "<="),
            "minimum_target_margin": numerical(
                target["candidate_min_target_margin"], mode["min_target_margin"], ">="),
            "protected_argmax_changes": numerical(protection["argmax_changes"], 0, "=="),
            "target_correct": numerical(target["candidate_correct"], 8, "=="),
            "fit_mean_nll_change": numerical(fit["mean_nll_change"], 0, "<="),
            "fit_article_quarter_cvar": numerical(
                fit["worst_quarter_article_cvar_nll_change"], 0, "<="),
            "fit_mean_kl": numerical(fit["mean_kl_parent_candidate"], 0.01, "<="),
        }
    identity = {name: {"observed": value if type(value) is bool else None,
                       "threshold": True, "relation": "is True",
                       "passed": type(value) is bool and value}
                for name, value in integrity.items()}
    eligible = (all(item["passed"] for gates in checks.values() for item in gates.values())
                and all(item["passed"] for item in identity.values()))
    return {"schema": "hepta.fit-risk-saved-qualification.v1", "eligible": bool(eligible),
            "selection_basis": "target+protection+fit",
            "old_diagnostic_used_for_eligibility": False,
            "gates": checks, "integrity": identity}
