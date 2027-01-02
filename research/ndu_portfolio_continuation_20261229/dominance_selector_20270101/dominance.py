"""Exact finite-law dominance for the frozen eight-slot image/video catalog."""
from fractions import Fraction

from shared_capture_conditional_selector_v1.conditional_law import CellLaw, SCALE, rational
from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery, PROFILE, catalog
from shared_capture_conditional_selector_v1.return_contract import digest, sha

INVERSE_SLOPE_UPPER = Fraction(33, 32)


def dominant_plan(paid, law):
    """Return a feasible plan only after exact positive margins against every rival.

    This compares the original quantized terminal vectors, preserves all eight
    stage fees, and uses no numerical value for a discarded plan. The law is an
    empirical, self-excluded, uniform capture law, not a true conditional law.
    """
    if type(paid) is not PaidQuery or type(law) is not CellLaw:
        raise ValueError("original typed paid query and empirical law")
    dt, rho, lam, beta, bound, _ = map(Fraction.from_float, PROFILE)
    if (PROFILE != (1.0, .02, .005, .1, 4.0, .03125) or dt != 1
            or rho <= lam or 1 + rho + lam > INVERSE_SLOPE_UPPER
            or beta * bound > 1):
        raise ValueError("frozen monotone profile and inverse slope bounds")
    sha(law.generation, "law generation")
    n = len(law.capture_ids)
    if (not 1 <= n <= 21 or len(set(law.capture_ids)) != n
            or paid.capture_id != law.query_capture_id or paid.capture_id in law.capture_ids
            or law.cell != paid.features["cell"] or len(law.video_losses) != n
            or len(law.sample_image_losses) != n):
        raise ValueError("bound empirical support with query self-exclusion")
    images = law.sample_image_losses
    if (any(type(x) is not Fraction or not 0 <= x <= Fraction(1, 8) for x in images)
            or type(law.image_point) is not Fraction or law.image_point != sum(images) / n
            or any(type(row) is not tuple or len(row) != 4 or
                   any(type(x) is not Fraction or not 0 <= x <= Fraction(1, 32) for x in row)
                   for row in law.video_losses)):
        raise ValueError("declared image/video support bounds and original image mean")
    plans = catalog(paid)
    image_plans = [p for p in plans if p["image"]]
    selected = max(image_plans, key=lambda p: p["video"]) if image_plans else plans[0]
    if not image_plans and (len(plans) != 1 or selected["key"] != "image0_video0"):
        raise ValueError("no proven image-free optimum")
    terminals = {p["key"]: law.terminal_ticks(p["image"], p["video"]) for p in plans}
    chosen_values = terminals[selected["key"]]
    chosen_fees = [s["fee_rate_ticks"] for s in selected["steps"]]
    rows = []
    for plan in plans:
        fees = [s["fee_rate_ticks"] for s in plan["steps"]]
        # Popoviciu's bound on [-4,0] and sqrt(1+v)-1 <= v/2.
        # Subsequent backups are singletons. H^{-1}(a) >= a for a <= 0.
        lower_domain = min(Fraction(t, SCALE) for t in terminals[plan["key"]])
        lower_domain -= beta * bound * bound / 8 + Fraction(sum(fees), SCALE)
        if len(fees) != 8 or min(fees) < 0 or lower_domain < -bound:
            raise ValueError("eight nonnegative fees and invariant root domain")
        if plan["key"] == selected["key"]:
            continue
        delta = min(Fraction(a - b, SCALE) for a, b in
                    zip(chosen_values, terminals[plan["key"]]))
        extra_fees = tuple(max(a - b, 0) for a, b in zip(chosen_fees, fees))
        margin = delta / INVERSE_SLOPE_UPPER ** 8 - Fraction(sum(extra_fees), SCALE)
        if delta <= 0 or margin <= 0:
            raise ValueError("strict recursive dominance not established")
        rows.append(dict(discarded_key=plan["key"], terminal_gap=rational(delta),
                         positive_stage_fee_differences=list(extra_fees),
                         generation_value_gap_lower=rational(margin)))
    proof = dict(schema="hepta.finite-catalog-dominance.v1", paid_query_digest=paid.identity(),
        law_generation=law.generation, law_report_digest=digest(law.report()),
        feasible_plan_keys=[p["key"] for p in plans], selected_key=selected["key"],
        catalog_digest=digest(plans), slope_upper=rational(INVERSE_SLOPE_UPPER),
        comparisons=rows, strictly_dominates_all_other_feasible_plans=True,
        mathematical_scope="frozen empirical support, original quantization and eight-slot fees",
        counts=dict(support_atoms=n, terminal_vectors=len(plans),
                    terminal_scalar_values=len(plans) * n,
                    compared_terminal_pairs=(len(plans) - 1) * n,
                    compared_stage_fee_pairs=(len(plans) - 1) * 8),
        true_conditional_error_bound=None, numerical_plan_ranking_performed=False)
    return selected, proof
