"""Algebra-only copy/neural reduction under the pinned reference contract.

No inverse, tensor, owner, file or transcendental operation. Rebuilding the
frozen catalog advances its WORK counters. Callers retain those counts and host
time; the same declared fixed planning base covers these proof checks.
"""
from fractions import Fraction as Q
from struct import pack
import catalog15 as catalog_source
from shared_capture_conditional_selector_v1.conditional_law import CellLaw
from shared_capture_conditional_selector_v1.portfolio_catalog import PROFILE, PRICE_SPEC
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha

SCALE = 10_000_000_000
SLOTS = 8
RESIDUALS_PER_ROOT = 283
BASE_TICKS = 1_300_000
PROFILE_WORDS = (
    "3ff0000000000000", "3f947ae147ae147b", "3f747ae147ae147b",
    "3fb999999999999a", "4010000000000000", "3fa0000000000000",
)
SOURCE_BINDINGS = {
    "catalog15_sha256": "467d0e160b3798336dc22bf4bbb726c45755fd5b8a3b9d38aa57e8544d82b709",
    "portfolio_catalog_sha256": "a943a34a6451c0b7bdc53d6fd80fdbe24c358759c90c5f2805716da9f99b4d66",
    "conditional_law_sha256": "b409f216a25d31524cebee39ddd6e626e56271301c103cf7750cd26bb9bbc41a",
    "return_contract_sha256": "d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69",
    "numeric15_reviewed_git_blob": "e3ce189d24b91d75be5512939c369595db2f9533",
}
COST_CONTRACT = {
    "schema": "hepta.copy15-comparison-cost.v1",
    "fixed_base_ticks": BASE_TICKS,
    "residual_evaluation_ticks": 1,
    "residual_evaluations_per_completed_root": RESIDUALS_PER_ROOT,
    "generation_roots_per_evaluated_plan": SLOTS,
    "common_setup_roots": 1,
    "rational_proof_checks_covered_by_same_fixed_base": True,
    "additional_proof_fee_ticks": 0,
    "host_time_is_measured_separately": True,
    "residual_count_is_not_cpu_instructions": True,
}


def rational(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def fraction_record(row):
    if (type(row) is not list or len(row) != 2
            or any(type(x) is not str or len(x) > 1024 for x in row)):
        raise ValueError("bounded pair of rational coefficient strings")
    value = Q(int(row[0]), int(row[1]))
    if [str(value.numerator), str(value.denominator)] != row:
        raise ValueError("reduced canonical rational coefficient")
    return value


def checked_backend(contract, expected_source_generation):
    """Use the actual exported a; the caller authenticates the frozen source."""
    sha(expected_source_generation, "verified complete source generation")
    if (len(PROFILE) != 6 or any(type(x) is not float for x in PROFILE)
            or tuple(pack(">d", x).hex() for x in PROFILE) != PROFILE_WORDS):
        raise ValueError("frozen six profile words")
    expected = {
        "schema": "hepta.copy15-ndu-backend.v1",
        "source_generation": expected_source_generation,
        "profile_words": list(PROFILE_WORDS),
        "H": "a*u+lambda_coefficient*logcosh(u)",
        "aggregation": "mean-delta*fee-beta*delta*(sqrt(1+variance/delta)-1)",
        "law": "uniform same-capture terminal atoms; singleton earlier continuations",
        "precision": 90, "rounding": "ROUND_HALF_EVEN", "certified_intervals": False,
    }
    if (type(contract) is not dict or set(contract) != set(expected)|{"ratios"}
            or canonical({k: contract[k] for k in expected}) != canonical(expected)):
        raise ValueError("actual numeric15 schema/source/clock contract")
    words = contract["ratios"]
    if (type(words) is not dict
            or set(words) != {"delta", "rho", "lambda_coefficient", "beta", "M", "R", "a"}):
        raise ValueError("actual exported coefficient fields")
    values = {k: fraction_record(v) for k, v in words.items()}
    delta, rho_word, lam_word, beta_word, bound, rate = map(Q.from_float, PROFILE)
    # These equalities belong to this reviewed numeric15 expression, not to all
    # kernels with a field named rho. In particular F64(1.02) is not this a.
    if values != dict(delta=delta, rho=rho_word, lambda_coefficient=lam_word,
                      beta=beta_word, M=bound, R=rate,
                      a=Q(293994983674745979, 288230376151711744)):
        raise ValueError("actual exported coefficients differ from audited numeric15")
    if values["delta"] != 1:
        raise ValueError("scaled/unscaled risk equivalence requires unit dt")
    return values


def total_owner_operations(plan):
    return (plan["generation_owner_operations"]+plan["cleanup_owner_operations"]
            + plan["close_owner_operations"])


def reduction(task, paid, law, plans, *, backend_contract, cost_contract,
              expected_source_generation):
    """Conservative I/O-free arithmetic gate, without execution authority.

    Upstream authenticates pinned sources, full bank/witness, known-copy target
    and the fresh five-process owner. A malformed paid query raises from
    catalog(); a failed reduction premise retains the full feasible frontier.
    """
    complete = catalog_source.catalog(task, paid)
    keys = [p["key"] for p in complete]
    count = len(keys)
    full_roots = SLOTS*count+1
    full_fee = BASE_TICKS+RESIDUALS_PER_ROOT*full_roots
    fallback = {
        "schema": "hepta.copy15-dominance-reduction.v1", "authority": "DENY_ALL",
        "status": "FULL_FRONTIER_REQUIRED", "complete_feasible_keys": keys,
        "kept_keys": keys, "pruned_keys": [], "certified_pairs": [],
        "task_digest": task.identity(), "paid_query_digest": paid.identity(),
        "catalog_digest": digest(complete), "catalog_rebuild_calls": 1,
        "additional_inverse_solves": 0, "candidate_values_computed": 0,
        "full_scan_roots_if_separately_admitted": full_roots,
        "full_scan_setup_fee_ticks_if_cost_contract_admitted": full_fee,
        "all_retained_values_still_require_numeric_admission": True,
        "owner_commit_eligible": False,
    }
    try:
        if task.source_generation != expected_source_generation:
            raise ValueError("task and verified numerical source generation differ")
        if (type(plans) is not list or canonical(plans) != canonical(complete)
                or not 1 <= count <= 15 or len(set(keys)) != count):
            raise ValueError("complete original feasible catalog, no silent omissions")
        coefficients = checked_backend(backend_contract, expected_source_generation)
        if canonical(cost_contract) != canonical(COST_CONTRACT):
            raise ValueError("proof cost must be admitted in the same fixed base")
        if (PRICE_SPEC["scale"] != SCALE
                or PRICE_SPEC["resource_ticks_per_unit"] != [10, 1_000_000, 10_000, 10]
                or PRICE_SPEC["owner_operation_ticks"] != 100_000
                or PRICE_SPEC["selector_fixed_ticks"] != 1_000_000
                or PRICE_SPEC["native_tick_price"] != 1
                or PRICE_SPEC["selector_reservations"] != 2
                or PRICE_SPEC["setup_coordinator_operations"] != 1):
            raise ValueError("unchanged actual resource, owner and planning prices")
        a, lam, beta, bound, rate = (coefficients[k]
            for k in ("a", "lambda_coefficient", "beta", "M", "R"))
        if not (bound >= 1 and lam >= 0 and beta >= 0
                and a > 1+lam and beta*bound <= 1):
            raise ValueError("coefficient-level monotone invariant box")
        capacity = (a-1-lam)*bound
        working_radius = Q(1)
        working_capacity = (a-1-lam)*working_radius
        # numeric15 additionally admits only arguments >= -M. A root box
        # alone does not imply this; use the terminal-supported smaller box.
        fee_cap = min(capacity, working_capacity, rate, bound-working_radius)
        maximum_fee = Q(full_fee, SCALE)
        if maximum_fee > fee_cap:
            raise ValueError("full setup fails root-box, argument or fee-rate admission")
        for plan in complete:
            if len(plan["steps"]) != SLOTS:
                raise ValueError("same eight-slot clock including cleanup")
            for step in plan["steps"]:
                fee = step["fee_rate_ticks"]
                if type(fee) is not int or not 0 <= Q(fee, SCALE) <= fee_cap:
                    raise ValueError("stage fails root-box, argument or fee-rate admission")
                maximum_fee = max(maximum_fee, Q(fee, SCALE))
        if type(law) is not CellLaw:
            raise ValueError("exact uniform paired finite CellLaw type")
        sha(law.generation, "finite law generation")
        if (type(law.capture_ids) is not tuple or type(law.cell) is not int
                or any(type(x) is not str or not 1 <= len(x) <= 64 for x in law.capture_ids)):
            raise ValueError("bounded exact support identities")
        n = len(law.capture_ids)
        if (not 1 <= n <= 21 or len(set(law.capture_ids)) != n
                or law.query_capture_id != paid.capture_id
                or law.cell != paid.features["cell"]
                or paid.capture_id in law.capture_ids
                or len(law.video_losses) != n
                or len(law.sample_image_losses) != n):
            raise ValueError("nonempty self-excluded query-bound support")
        if type(law.image_point) is not Q or not 0 <= law.image_point <= 1:
            raise ValueError("nonnegative bounded neural image point")
        for row in law.video_losses:
            if (type(row) is not tuple or len(row) != 4
                    or any(type(x) is not Q or not 0 <= x <= 1 for x in row)):
                raise ValueError("same paired four-frame finite loss support")
        for x in law.sample_image_losses:
            if type(x) is not Q or not 0 <= x <= 1:
                raise ValueError("bounded original image support")
        if sum(law.sample_image_losses, Q(0))/n != law.image_point:
            raise ValueError("original cell-mean image estimator")
        # No terminal values are evaluated. Floor preserves order, and
        # floor(x-SCALE/2)+SCALE/2=floor(x), since SCALE/2 is integral.
        by_key = {p["key"]: p for p in complete}
        pairs, discarded = [], set()
        for neural in complete:
            if neural["image_mode"] != "neural":
                continue
            copy_key = catalog_source.route_key("known_copy", neural["video"])
            if copy_key not in by_key:
                raise ValueError("feasible copy witness missing")
            copied = by_key[copy_key]
            fee_differences = []
            for old, new in zip(neural["steps"], copied["steps"]):
                if (old["slot"] != new["slot"]
                        or any(c > b for c, b in zip(new["physical_cost"], old["physical_cost"]))
                        or any(c > b for c, b in zip(new["cumulative_physical"], old["cumulative_physical"]))
                        or new["cumulative_owner_operations"] > old["cumulative_owner_operations"]):
                    raise ValueError("slotwise physical or owner dominance")
                difference = old["fee_rate_ticks"]-new["fee_rate_ticks"]
                if difference < 0:
                    raise ValueError("copy stage is more expensive")
                fee_differences.append(difference)
            if (total_owner_operations(copied) > total_owner_operations(neural)
                    or any(c > b for c, b in zip(copied["physical_cost"], neural["physical_cost"]))):
                raise ValueError("cleanup/close or final four-axis dominance")
            lower = Q(0)
            for difference in reversed(fee_differences):
                lower = (lower+Q(difference, SCALE))/a
            if lower <= 0:
                raise ValueError("this contract requires strict fee-only dominance")
            pairs.append({
                "discarded_key": neural["key"], "dominating_key": copy_key,
                "paired_terminal_order": "copy >= neural; no terminal values computed",
                "terminal_quantization": "common floor to scale 1e10",
                "fee_difference_ticks_by_slot": fee_differences,
                "generation_value_gap_lower": rational(lower),
                "discarded_value_computed": False,
            })
            discarded.add(neural["key"])
        kept = [key for key in keys if key not in discarded]
        roots = SLOTS*len(kept)+1
        fee = BASE_TICKS+RESIDUALS_PER_ROOT*roots
        saving = full_fee-fee
        if not kept or saving < 0 or Q(fee, SCALE) > fee_cap:
            raise ValueError("nonempty reduced frontier and setup-domain safety")
        return {
            **fallback, "status": "CERTIFIED_GENERATION_REDUCTION",
            "reduction_applied": bool(discarded), "kept_keys": kept,
            "pruned_keys": [key for key in keys if key in discarded],
            "certified_pairs": pairs, "law_generation": law.generation,
            "law_atom_count": n, "backend_contract": backend_contract,
            "cost_contract": COST_CONTRACT.copy(), "source_bindings": SOURCE_BINDINGS.copy(),
            "exact_domain_capacity": rational(capacity),
            "working_box_radius": rational(working_radius),
            "working_domain_capacity": rational(working_capacity),
            "argument_lower_bound": rational(-working_radius-maximum_fee),
            "evaluation_roots_if_completed": roots,
            "residual_evaluations_if_completed": roots*RESIDUALS_PER_ROOT,
            "setup_fee_ticks_if_completed": fee, "setup_fee_saving_ticks": saving,
            "ideal_setup_value_gain_lower": rational(Q(saving, SCALE)/a),
            "ideal_setup_value_gain_upper": rational(Q(saving, SCALE)/(a-lam)),
            "generation_maximum_preserved": True, "numeric_unique_winner_certified": False,
            "real_owner_qualification_performed": False,
        }
    except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError) as error:
        return {**fallback, "reason": str(error),
                "numeric_failure_must_not_remove_a_candidate": True}
