"""Three frozen raw-SGD proposals from one anchor and one complete VJP."""
import math
import numpy as np
import weighted_control_core as core
from weighted_control_objective import evaluate
from weighted_control_qualification_support import path_law, external_net_ce, retain_model

STEPS, MARGIN = (.001, .01, .1), 1e-10


def trial(parameters, observed, mean, signal, provider, tree, objective,
          gradient, arrays, actual_counts):
    source_ids = (signal.source_id, provider.source_id)
    baseline_paths = path_law(tree, objective)
    baseline_external = external_net_ce(baseline_paths)
    baseline_ndu = -objective.loss
    if abs(baseline_external-objective.metrics["root_physical_flat_ce_diagnostic"]) > 2e-13:
        raise AssertionError("independent anchor physical terminal CE differs")
    norms = {key: float(np.linalg.norm(value)) for key, value in gradient.items()}
    norm = math.sqrt(math.fsum(value*value for value in norms.values()))
    if not math.isfinite(norm) or norm <= 0 or set(gradient) != set(core.SHAPES):
        raise AssertionError("one finite nonzero gradient of exactly the nine model blocks is required")
    for key, value in gradient.items():
        arrays["anchor_gradient_"+key] = value
    records = []
    all_paths = {"baseline": baseline_paths}
    for index, step in enumerate(STEPS):
        candidate = {key: parameters[key]-step*gradient[key] for key in parameters}
        for key, value in candidate.items():
            arrays[f"candidate_{index}_parameter_{key}"] = value
        before = dict(actual_counts)
        row = {"index": index, "raw_sgd_step": step, "same_anchor_gradient_norm": norm,
               "eligible": False, "success": False}
        try:
            candidate_tree = core.forward(candidate, observed, mean, signal)
            candidate_objective = evaluate(candidate_tree, provider.bind(observed))
            records_for_candidate = path_law(candidate_tree, candidate_objective)
            external = external_net_ce(records_for_candidate)
            ndu = -candidate_objective.loss
            if abs(external-candidate_objective.metrics["root_physical_flat_ce_diagnostic"]) > 2e-13:
                raise AssertionError("independent candidate physical terminal CE differs")
            retain_model(arrays, f"candidate_{index}", candidate, candidate_tree, candidate_objective)
            all_paths[f"candidate_{index}"] = records_for_candidate
            row.update(success=True, recursive_ndu=ndu, external_net_ce=external,
                ndu_gain=ndu-baseline_ndu, external_net_ce_gain=external-baseline_external,
                mean_physical_work=candidate_objective.metrics["mean_physical_work"],
                metrics=candidate_objective.metrics,
                eligible=(ndu > baseline_ndu+MARGIN and external >= baseline_external+MARGIN))
        except (ValueError, FloatingPointError, AssertionError) as error:
            row.update(exception=type(error).__name__, reason=str(error))
        row["actual_calls_during_proposal"] = {key: value-before.get(key, 0)
            for key, value in actual_counts.items() if value != before.get(key, 0)}
        records.append(row)
    eligible = [row for row in records if row["eligible"]]
    selected = min(eligible, key=lambda row: (-row["recursive_ndu"], row["index"])) if eligible else None
    if source_ids != (signal.identity(), provider.identity()):
        raise AssertionError("a frozen synthetic law was changed by training")
    return {"method": "raw SGD, no normalization; three independent proposals from the same anchor",
        "steps": STEPS, "full_anchor_vjp_calls": 1, "anchor_gradient_l2_norm": norm,
        "anchor_gradient_block_norms": norms, "optimized_blocks": tuple(core.SHAPES),
        "law_parameters_optimized": False, "visible_kernel_source_id": source_ids[0],
        "conditional_target_map_source_id": source_ids[1],
        "baseline": {"recursive_ndu": baseline_ndu, "external_net_ce": baseline_external,
                     "mean_physical_work": objective.metrics["mean_physical_work"]},
        "candidate_records": records, "selected": "baseline" if selected is None else f"candidate_{selected['index']}",
        "eligibility_rule": "NDU > baseline+1e-10 AND independent external net CE >= baseline+1e-10",
        "selection_rule": "highest eligible NDU; lowest fixed index on ties; otherwise baseline",
        "margin_is_outward_rounding_bound": False, "statistical_confidence_claimed": False,
        "scope": "two predeclared public synthetic contexts and complete known F64 path laws, not a holdout population"}, all_paths
