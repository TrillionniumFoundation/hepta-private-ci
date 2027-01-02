"""Exact surrogate-coefficient coordinates for the fixed five-u64 HIA gate.

The original finite-law adapter owns the payoff, fees, root and MM comparison.
The encoded coordinates are not the moments of a replacement payoff law.
No native call, model execution, checkpoint write or physical admission occurs.
"""
from fractions import Fraction as F

from cell_global_mm_adapter import Parameters, compare_declared_policies
from cell_terminal_law import identity, require
from joint_moment_state import MAX_OPERATIONS, Work

U64_MAX = (1 << 64) - 1
HIA_CORE_SHA256 = "ef33119f890c0e8f8d28df09780fcb72eda4546bc945996854cf2039b9047e3c"
HIA_ORIGINAL_QUALIFICATION_RUN = 53254162237


class _BindingWork(Work):
    """Share the original 8192-operation budget and retain every returned op."""
    def used(self):
        nested = self.journal.get("adapter_journal", {})
        return (nested.get("checked_operations", 0) +
                nested.get("core_journal", {}).get("checked_operations", 0) +
                self.journal["checked_operations"])

    def op(self, mode, left, right):
        require(self.used() < MAX_OPERATIONS, "combined original operation bound")
        rows = self.journal["derived_operations"]
        require(len(rows) < 128, "fixed embedding operation-prefix bound")
        value = super().op(mode, left, right)
        rows.append({"mode": mode, "left": left, "right": right, "result": value})
        return value


def _round_word(work, value, upward, label):
    work.number(value)
    require(value >= 0, "nonnegative scaled word required: " + label)
    rows = work.journal["integer_rounds"]
    require(len(rows) < 7, "fixed seven-round bound")
    quotient, remainder = divmod(value.numerator, value.denominator)
    rounded = quotient + int(upward and remainder != 0)
    rows.append({"label": label, "exact": value, "upward": upward, "rounded": rounded})
    require(0 <= rounded <= U64_MAX, "u64 scaled-word domain: " + label)
    return rounded


def _coordinates(work, role, moments, coefficients):
    record = {"mean": moments["mean"], "raw_second": moments["second"]}
    work.journal["coordinates"][role] = record
    work.journal["current_role"] = role
    record["linear_mean"] = work.op("mul", coefficients["k"], record["mean"])
    record["M"] = work.op("sub", coefficients["offset"], record["linear_mean"])
    record["Q"] = work.op("mul", coefficients["q_factor"], record["raw_second"])
    work.journal["current_role"] = None
    return record


def bind_declared_policies(baseline, candidate, parameters, fixed_scale, extra_debit, journal):
    """Bind one complete comparison; inputs and extra_debit use original units.

    fixed_scale is a positive exact integer. Unknown original evidence remains
    KEEP_UNRESOLVED. Invalid inputs or arithmetic-domain failures raise with
    the complete original comparison and all completed derived prefixes kept.
    """
    with _BindingWork(journal, "fixed_hia_surrogate_coefficient_embedding") as work:
        journal.update(adapter_journal={}, adapter_entered=False, adapter_returned=False,
                       derived_operations=[], integer_rounds=[], coefficients={},
                       coordinates={}, current_role=None, bound_stages={},
                       binding_preimage=None, stage="INPUT", native_calls=0,
                       policy_activation=False)
        require(type(parameters) is Parameters, "original Parameters required")
        require(type(fixed_scale) is int and 1 <= fixed_scale <= U64_MAX,
                "positive exact u64 scale required")
        work.number(extra_debit)
        require(extra_debit >= 0, "nonnegative explicit extra debit required")
        journal["stage"], journal["adapter_entered"] = "ORIGINAL_ADAPTER", True
        adapter = compare_declared_policies(baseline, candidate, parameters,
                                            journal["adapter_journal"])
        journal["adapter_returned"], journal["adapter_result"] = True, adapter
        result = {"schema": "hepta.fixed-hia.coefficient-binding.v2",
                  "decision": "KEEP_UNRESOLVED", "words": None,
                  "native_gate_executed": False, "native_calls": 0,
                  "actual_coverage_admitted": False, "cost_ledger_admitted": False,
                  "policy_activation": False, "parameter_update_performed": False,
                  "global_policy_optimum_claimed": False,
                  "coordinates_are_a_new_payoff_law": False,
                  "original_adapter_decision": adapter["decision"],
                  "advisory_policy_identity": adapter["advisory_policy_identity"]}
        if adapter["decision"] == "KEEP_UNRESOLVED":
            result["reason"] = adapter["reason"]
            journal["combined_checked_operations"] = work.used()
            journal["stage"] = "ORIGINAL_HOLD"
            return work.finish(result)
        original = journal["adapter_journal"]
        require(adapter["schema"] == "hepta.cell-global-terminal-adapter.v1" and
                original["core_returned"] and adapter["finite_law_checked"],
                "complete original declared-law core required")
        core = adapter["core_result"]
        require(core == original["core_result"] and
                original["parameter_freeze"] == identity(original["parameter_freeze_preimage"]),
                "one complete original comparison freeze required")
        require(core["surrogate_G_difference"][0] == core["surrogate_G_difference"][1],
                "exact finite-atom surrogate difference required")
        for flag in ("actual_coverage_admitted", "cost_ledger_admitted", "policy_activation",
                     "parameter_update_performed", "global_policy_optimum_claimed"):
            require(core[flag] is False, "original mathematical scope required")
        lower, upper = baseline.contract.payoff_box
        journal["stage"] = "COEFFICIENTS"
        c = journal["coefficients"]
        c["beta_eta"] = work.op("mul", parameters.beta, parameters.eta)
        c["linear_extra"] = work.op("div", c["beta_eta"], parameters.scale)
        c["linear"] = work.op("add", F(1), c["linear_extra"])
        c["k"] = work.op("div", work.op("mul", F(16), c["linear"]), F(15))
        c["k_lower"] = work.op("mul", c["k"], lower)
        c["k_upper"] = work.op("mul", c["k"], upper)
        c["offset"] = max(c["k_lower"], c["k_upper"])
        c["M_support"] = work.op("sub", c["offset"], min(c["k_lower"], c["k_upper"]))
        c["q_factor"] = work.op("div", work.op("mul", F(4), parameters.beta), parameters.scale)
        c["lower_squared"] = work.op("mul", lower, lower)
        c["upper_squared"] = work.op("mul", upper, upper)
        c["Q_support"] = work.op("mul", c["q_factor"], max(c["lower_squared"], c["upper_squared"]))
        require(c["M_support"] >= 0 and c["Q_support"] >= 0,
                "nonnegative encoded support required")
        scale = F(fixed_scale)
        journal["stage"] = "SUPPORT_WORDS"
        bound_m = _round_word(work, work.op("mul", scale, c["M_support"]), True, "support_M")
        bound_q = _round_word(work, work.op("mul", scale, c["Q_support"]), True, "support_Q")
        pair = []
        for role, upward in (("baseline", False), ("candidate", True)):
            journal["stage"] = "COORDINATES_" + role
            coordinate = _coordinates(work, role, original["laws"][role]["moments"], c)
            require(0 <= coordinate["M"] <= c["M_support"] and
                    0 <= coordinate["Q"] <= c["Q_support"],
                    "coordinates must fit the original common support")
            pair.extend((
                _round_word(work, work.op("mul", scale, coordinate["M"]), upward, role + "_M"),
                _round_word(work, work.op("mul", scale, coordinate["Q"]), upward, role + "_Q")))
        journal["stage"] = "DEDUCTION"
        stages = journal["bound_stages"]
        stages["old_gap"] = core["baseline_actual_anchor_gap_upper"]
        stages["errors"] = (baseline.evaluation_error.bound, candidate.evaluation_error.bound)
        stages["deduction_original"] = work.total(
            (stages["old_gap"], *stages["errors"], extra_debit, parameters.threshold))
        stages["denominator"] = work.op("mul", F(16), scale)
        deduction = _round_word(work, work.op("mul", stages["denominator"],
                                stages["deduction_original"]), True, "deduction")
        # Nonnegative operands make this full-support bound sufficient for
        # every prefix of the unchanged native checked-add schedule.
        stages["support_total"] = 15 * bound_m + 2 * bound_q + deduction
        require(stages["support_total"] <= U64_MAX, "uniform native checked-add u64 domain")
        old_m, old_q, new_m, new_q = pair
        stages["left"] = 15 * old_m + 2 * old_q
        stages["right"] = 15 * new_m + 2 * new_q + deduction
        require(0 <= stages["left"] <= U64_MAX and 0 <= stages["right"] <= U64_MAX,
                "actual native checked-add u64 domain")
        stages["surplus"] = stages["left"] - stages["right"]
        journal["stage"] = "EXACT_BOUND_JOIN"
        stages["rounded_lower"] = work.op("div", F(stages["surplus"]), stages["denominator"])
        stages["original_lower"] = work.op(
            "sub", work.op("sub", core["actual_J_gain_lower"], extra_debit), parameters.threshold)
        stages["quantization_loss"] = work.op("sub", stages["original_lower"], stages["rounded_lower"])
        stages["quantization_bound"] = work.op("div", F(35), stages["denominator"])
        require(0 <= stages["quantization_loss"] < stages["quantization_bound"],
                "exact coefficient difference and directed-rounding join")
        accepts = stages["surplus"] > 0
        require(not accepts or core["accepted_under_declared_assumptions"],
                "rounded native advice cannot strengthen the original MM bound")
        words = (old_m, old_q, new_m, new_q, deduction)
        preimage = {
            "schema": "hepta.fixed-hia.coefficient-freeze.v2",
            "original_comparison": original["parameter_freeze_preimage"],
            "original_comparison_identity": original["parameter_freeze"],
            "original_baseline_gap_upper": stages["old_gap"],
            "original_evaluation_errors": stages["errors"],
            "extra_debit": extra_debit, "threshold": parameters.threshold,
            "lower": lower, "upper": upper, "fixed_scale": fixed_scale,
            "coefficients": c, "coordinates": journal["coordinates"],
            "core_sha256": HIA_CORE_SHA256, "words": words}
        journal["binding_preimage"] = preimage
        result.update(
            decision="CANDIDATE_MATHEMATICAL_ADVICE" if accepts else "KEEP_NOT_CERTIFIED",
            binding_identity=identity(preimage), words=words,
            integer_surplus=stages["surplus"], host_exact_word_decision=accepts,
            adjusted_gain_minus_threshold_lower=stages["rounded_lower"],
            original_adjusted_gain_minus_threshold_lower=stages["original_lower"],
            actual_quantization_loss=stages["quantization_loss"],
            strict_quantization_loss_upper=stages["quantization_bound"],
            fixed_core_sha256=HIA_CORE_SHA256,
            fixed_core_original_qualification_run=HIA_ORIGINAL_QUALIFICATION_RUN,
            all_native_checked_adds_fit=True, finite_domain_only=True,
            asymptotic_claim=False,
            advisory_policy_identity=(
                core["declared_comparison"]["candidate"]["policy"] if accepts else
                core["declared_comparison"]["baseline"]["policy"]))
        journal["combined_checked_operations"] = work.used()
        require(journal["combined_checked_operations"] <= MAX_OPERATIONS,
                "combined original operation bound")
        journal["stage"] = "COMPLETE"
        return work.finish(result)
