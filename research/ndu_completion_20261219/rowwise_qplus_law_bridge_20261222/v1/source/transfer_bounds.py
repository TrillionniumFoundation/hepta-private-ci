"""Per-seed deterministic CE transfer; negative bounds remain completed results."""
from fractions import Fraction as F
from interval_math import total
from exact_law import fraction_hex
from forward_ledger import need


def finish(anchor, rows):
    old_floor, old_mean, source_record = anchor
    need(len(rows) == 512 and [r["input_index"] for r in rows] == list(range(512)), "all_seed_inputs")
    mean = total(r["gain"] for r in rows).over(512)
    debit = sum((r["debit"] for r in rows), F(0)) / 512
    lower = old_floor - debit
    saved_interval_lower = old_mean.lower() - debit
    compatible_low, compatible_high = saved_interval_lower, old_mean.upper() + debit
    contradiction = mean.upper() < lower
    intersects_saved_transfer = mean.upper() >= compatible_low and mean.lower() <= compatible_high
    need(not contradiction and intersects_saved_transfer, "independent_mean_transfer_contradiction")
    names = tuple(rows[0]["deltas"])
    delta = {k: sum((r["deltas"][k] for r in rows), F(0)) / 512 for k in names}
    old_delta = {k: sum((r["old_deltas"][k] for r in rows), F(0)) / 512 for k in rows[0]["old_deltas"]}
    negative = {
        "CE_upper_negative": [r["input_index"] for r in rows if r["gain"].hi < 0],
        "CE_lower_nonpositive": [r["input_index"] for r in rows if r["gain"].lo <= 0],
        "quality_decreases": [r["input_index"] for r in rows if r["deltas"]["quality"] < 0],
        "reward_decreases": [r["input_index"] for r in rows if r["deltas"]["reward"] < 0],
        "MAC_increases": [r["input_index"] for r in rows if r["deltas"]["macs"] > 0],
        "correctness_decreases": [r["input_index"] for r in rows if r["deltas"]["correct"] < 0],
        "pixel_error_increases": [r["input_index"] for r in rows if r["deltas"]["pixel_error"] > 0]}
    checks = dict(old_strict_floor_positive=old_floor > 0, transferred_lower_positive=lower > 0,
                  new_interval_positive=mean.lo > 0, no_lower_bound_contradiction=not contradiction,
                  independent_old_mean_transfer_intersects=intersects_saved_transfer)
    return dict(seed=source_record["seed"], anchor=source_record, inputs=512,
        strict_bridge_positive=all(checks.values()), checks=checks,
        original_V3_acceptance_unchanged=True, deployment=False, c_hex=source_record["c_hex"],
        old_LB_floor_exact=fraction_hex(old_floor), paired_error_debit_exact=fraction_hex(debit),
        new_strict_lower_exact=fraction_hex(lower), new_strict_lower_display=float(lower),
        new_actual_qplus_paired_mean_interval=mean.record(),
        old_saved_actual_paired_mean_interval=old_mean.record(),
        from_old_saved_mean_lower_exact=fraction_hex(saved_interval_lower),
        old_saved_mean_plus_minus_debit=[fraction_hex(compatible_low), fraction_hex(compatible_high)],
        new_mean_lower_confirms_transferred_LB=mean.lower() >= lower,
        mean_new_expected_deltas={k: fraction_hex(v) for k, v in delta.items()},
        mean_new_expected_deltas_display={k: float(v) for k, v in delta.items()},
        mean_old_expected_deltas={k: fraction_hex(v) for k, v in old_delta.items()},
        mean_qplus_history_TV={arm: fraction_hex(sum((r["qplus_TV"][arm] for r in rows), F(0)) / 512)
                              for arm in ("baseline", "edited")},
        mean_Pstar_history_TV_outward={arm: total(r["pstar_TV_upper"][arm] for r in rows).over(512).record()
                                      for arm in ("baseline", "edited")},
        mean_reward_sup_exact=fraction_hex(sum((r["reward_sup"] for r in rows), F(0)) / 512),
        per_input_negative_or_unresolved_indices=negative,
        scope="Mean of 512 conditional paired CE values, not CE of a world mixture; no pooled replacement of this seed gate.",
        boundary="Nonpositive gain or worsening quality/cost is retained. Source, arithmetic or I/O failure stops the run.")

