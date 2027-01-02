"""One whole-policy comparison using the frozen exact MM kernel.

Pure numerical advice over explicitly supplied finite atoms; no owner calls,
CURRENT change, probability/output blending, deployment or physical cost claim.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from joint_moment_state import MAX_OPERATIONS, Work
from mm_acceptance import certify_edit
from cell_terminal_law import (CostMode, FrozenLaw, admit_contract,
                               admit_law, identity, reduce_law, require)


@dataclass(frozen=True)
class Parameters:
    beta: F
    delta: F
    eta: F
    scale: F
    baseline_root: tuple
    threshold: F


def compare_declared_policies(baseline, candidate, parameters, journal):
    with Work(journal, "cell_declared_global_terminal_adapter") as work:
        journal.update(documents={}, document_bytes=0, laws={}, current_atom=None,
                       core_journal={}, core_entered=False, core_returned=False,
                       core_result=None, prepared_result=None)
        require(type(baseline) is FrozenLaw and type(candidate) is FrozenLaw,
                "two complete FrozenLaw objects required; digest-only receipts refused")
        contract = baseline.contract
        common = admit_contract(work, journal, "baseline", contract)
        candidate_common = admit_contract(work, journal, "candidate", candidate.contract)
        require(contract == candidate.contract and common == candidate_common,
                "same complete input/terminal/cost/units contract required")
        require(type(parameters) is Parameters, "exact frozen Parameters required")
        require(type(parameters.baseline_root) is tuple and len(parameters.baseline_root) == 2,
                "explicit baseline root interval required")
        for value in (parameters.beta, parameters.delta, parameters.eta, parameters.scale,
                      parameters.threshold, *parameters.baseline_root):
            work.number(value)
        require(0 <= parameters.beta <= 4 and 0 < parameters.delta <= 4 and
                contract.payoff_box[0] <= parameters.eta <= contract.payoff_box[1] and
                1 <= parameters.scale <= 64 and parameters.threshold >= 0 and
                1 <= parameters.baseline_root[0] <= parameters.baseline_root[1],
                "original auxiliary parameter domain")
        before = admit_law(work, journal, "baseline", baseline)
        after = admit_law(work, journal, "candidate", candidate)
        require(before["input_axis"] == after["input_axis"], "same ordered complete finite input law required")
        common["input_law"] = identity((common["input_law"], before["input_axis"]))
        freeze_preimage = {
            "schema": "hepta.cell-mm.comparison-freeze.v1",
            "objective_family": contract.family.value, "cost_mode": contract.cost_mode.value,
            "common": dict(common),
            "baseline": {"policy": before["policy"], "execution_law": before["execution_law"]},
            "candidate": {"policy": after["policy"], "execution_law": after["execution_law"]},
            "auxiliary": {"beta": parameters.beta, "delta": parameters.delta,
                          "eta": parameters.eta, "scale": parameters.scale,
                          "payoff_box": contract.payoff_box, "threshold": parameters.threshold,
                          "baseline_root": parameters.baseline_root},
            "evaluation_errors": {role: dict(journal["laws"][role]["evaluation_error"])
                                  for role in ("baseline", "candidate")},
        }
        journal["parameter_freeze_preimage"] = freeze_preimage
        parameter_freeze = identity(freeze_preimage)
        journal["parameter_freeze"] = parameter_freeze
        result = {"schema": "hepta.cell-global-terminal-adapter.v1",
                  "objective_family": contract.family.value,
                  "payoff_semantics": "net_terminal" if contract.cost_mode is CostMode.SUBTRACT_DECLARED_FEES
                                      else "quality_only",
                  "law_scope": "exact_declared_finite_atoms",
                  "baseline_anchor_scope": "same_declared_baseline_atoms",
                  "selection_kind": "whole_policy_comparison",
                  "advisory_policy_identity": before["policy"],
                  "decision": "KEEP_UNRESOLVED", "finite_law_checked": False,
                  "actual_coverage_admitted": False, "cost_ledger_admitted": False,
                  "owner_feasibility": "NOT_ESTABLISHED", "policy_activation": False,
                  "parameter_update_performed": False, "output_mixing_performed": False,
                  "global_policy_optimum_claimed": False, "core_result": None}
        journal["prepared_result"] = result
        if any(law.evaluation_error.bound is None for law in (baseline, candidate)):
            result["reason"] = "UNKNOWN_EVALUATION_ERROR"
            return work.finish(result)
        if contract.cost_mode is CostMode.SUBTRACT_DECLARED_FEES and any(
                row["unknown_cost"] for row in journal["laws"].values()):
            result["reason"] = "UNKNOWN_COST_IN_NET_TERMINAL_LAW"
            return work.finish(result)
        old = reduce_law(work, journal["laws"]["baseline"], contract)
        new = reduce_law(work, journal["laws"]["candidate"], contract)
        result["finite_law_checked"] = True
        comparison = {"schema": "hepta.global-ndu.mm-comparison.v1",
                      "objective_family": contract.family.value,
                      "baseline": {**common, "policy": before["policy"],
                                   "execution_law": before["execution_law"],
                                   "moment_evidence": identity(journal["laws"]["baseline"])},
                      "candidate": {**common, "policy": after["policy"],
                                    "execution_law": after["execution_law"],
                                    "moment_evidence": identity(journal["laws"]["candidate"])},
                      "baseline_anchor_evidence": identity((old, parameters.baseline_root)),
                      "evaluation_error_evidence": tuple(journal["laws"][role]["evaluation_error"]["evidence"]
                                                         for role in ("baseline", "candidate")),
                      "parameter_freeze": parameter_freeze}
        journal["comparison"] = comparison
        journal["core_entered"] = True
        value = certify_edit(old_mean=(old["mean"], old["mean"]),
                             old_second=(old["second"], old["second"]),
                             new_mean=(new["mean"], new["mean"]),
                             new_second=(new["second"], new["second"]),
                             beta=parameters.beta, delta=parameters.delta, eta=parameters.eta,
                             scale=parameters.scale, payoff_box=contract.payoff_box,
                             baseline_actual_mean=(old["mean"], old["mean"]),
                             baseline_actual_variance=(old["variance"], old["variance"]),
                             baseline_root=parameters.baseline_root,
                             error_old=baseline.evaluation_error.bound,
                             error_new=candidate.evaluation_error.bound, threshold=parameters.threshold,
                             comparison=comparison, journal=journal["core_journal"])
        journal["core_result"], journal["core_returned"] = value, True
        result["core_result"] = value
        combined = journal["checked_operations"] + journal["core_journal"]["checked_operations"]
        journal["combined_checked_operations"] = combined
        require(combined <= MAX_OPERATIONS, "combined original operation bound")
        result["decision"] = "CANDIDATE_MATHEMATICAL_ADVICE" if value["accepted_under_declared_assumptions"] else "KEEP_NOT_CERTIFIED"
        if value["accepted_under_declared_assumptions"]:
            result["advisory_policy_identity"] = after["policy"]
        return work.finish(result)
