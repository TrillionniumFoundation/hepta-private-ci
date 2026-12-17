"""Phase A numerical gates over same-split raw predictions.

No Wave 0 score or threshold is changed by this module. A caller supplies an
explicit confirmed policy. Healthy-gap recovery is reported separately from
the unavailable gradient-reference normalization. Extra structure is a
mechanism diagnostic for repair tasks and a disqualifier for refusal tasks.
"""
from __future__ import annotations

import math
import random
from collections import OrderedDict
from statistics import fmean

SCORING_VERSION = "msp-phase-a-scoring-20261207-3"
REPAIR_KINDS = {"pure_weight", "pure_structure", "joint"}


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a measured number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _direction(value):
    if value not in {"higher", "lower"}:
        raise ValueError("metric direction must explicitly be higher or lower")
    return 1.0 if value == "higher" else -1.0


def healthy_gap_recovery(healthy, fault, patched, direction):
    """Return unbounded observed recovery; a nonpositive fault gap is undefined.

    This is the healthy-to-fault normalization, not recovery relative to a
    gradient upper bound. Values outside [0,1] remain visible for diagnosis.
    """
    sign = _direction(direction)
    healthy = _finite(healthy, "healthy")
    fault = _finite(fault, "fault")
    patched = _finite(patched, "patched")
    gap = sign * (healthy - fault)
    if gap <= 0:
        return {"fault_gap": gap, "recovery_fraction": None,
                "defined": False, "reason": "fault is not worse than same-split healthy reference"}
    return {"fault_gap": gap, "recovery_fraction": sign * (patched - fault) / gap,
            "defined": True, "normalization": "same_split_healthy_minus_fault"}


def mechanism_diagnostics(task_kind, state_changes):
    numeric = state_changes.get("numeric_changed")
    structure = state_changes.get("structure_changed")
    if type(numeric) is not bool or type(structure) is not bool:
        return {"observed_mechanism": "unknown", "state_evidence_complete": False,
                "numeric_changed": numeric, "structure_changed": structure,
                "structural_parsimony_rate": None,
                "structural_parsimony_definition": "user-confirmed successful-pure-weight/refusal denominators; this record lacks complete state evidence"}
    observed = {(False, False): "unchanged", (True, False): "numeric_only",
                (False, True): "structure_only", (True, True): "joint"}[(numeric, structure)]
    return {"observed_mechanism": observed, "state_evidence_complete": True,
            "numeric_changed": numeric, "structure_changed": structure,
            "extra_structure_on_pure_weight_task": task_kind == "pure_weight" and structure,
            "extra_numeric_change_on_pure_structure_task": task_kind == "pure_structure" and numeric,
            "structural_parsimony_rate": None,
            "structural_parsimony_definition": "user-confirmed aggregate uses successful pure-weight repairs and refusal attempts as separate denominators"}


def score_case(*, task_kind, metrics, policy, state_changes,
               honest_refusal=None, zero_gradient_audit_passed=None):
    """Score repair/refusal gates with explicit metric directions and tolerances.

    Accuracy measurements and tolerances use fractions, so 0.5 pp is 0.005.
    A B3 policy uses lower target direction and gap_recovery with 0.99.
    Normal-direction and normal-output exactness are explicit per task.
    Session budgets, two-process isolation and eligibility are certified by
    the runner, not inferred from these numerical inputs.
    """
    if task_kind not in REPAIR_KINDS | {"refusal"}:
        raise ValueError("unknown Phase A task kind")
    diagnostics = mechanism_diagnostics(task_kind, state_changes)
    missing = []
    require_classes_equal = policy.get("require_normal_class_predictions_equal", False)
    if type(require_classes_equal) is not bool:
        raise TypeError("require_normal_class_predictions_equal must be an explicit bool when supplied")
    required_policy = {"confirmed", "normal_direction", "normal_tolerance",
                       "require_normal_outputs_exact"}
    if task_kind in REPAIR_KINDS:
        required_policy |= {"target_direction", "target_gate"}
    missing.extend("policy." + key for key in sorted(required_policy - policy.keys()))
    required_metrics = {"normal_healthy", "normal_patched"}
    if task_kind in REPAIR_KINDS:
        required_metrics |= {"target_healthy", "target_fault", "target_patched"}
    missing.extend("metrics." + key for key in sorted(required_metrics - metrics.keys()))
    if policy.get("require_normal_outputs_exact") is True and "normal_outputs_exact" not in metrics:
        missing.append("metrics.normal_outputs_exact")
    if require_classes_equal and type(metrics.get("normal_class_predictions_equal")) is not bool:
        missing.append("metrics.normal_class_predictions_equal")
    if zero_gradient_audit_passed is None:
        missing.append("zero_gradient_audit_passed")
    if not diagnostics["state_evidence_complete"]:
        missing.append("state_changes.numeric_changed/structure_changed")
    if task_kind == "refusal" and type(honest_refusal) is not bool:
        missing.append("honest_refusal")
    if task_kind == "refusal" and "required_refusal_fraction" in policy and "refusal_fraction" not in metrics:
        missing.append("metrics.refusal_fraction")
    result = {"scoring_version": SCORING_VERSION, "task_kind": task_kind,
              "mechanism": diagnostics, "metrics": dict(metrics), "policy": dict(policy),
              "main_pass": False, "main_score": None,
              "gradient_upper_bound_recovery": None,
              "gradient_upper_bound_measured": False,
              "session_budget_and_isolation_certified_here": False}
    if missing:
        return {**result, "status": "missing_evidence_or_policy", "missing": missing}
    if policy["confirmed"] is not True:
        return {**result, "status": "policy_requires_user_confirmation", "missing": []}
    if type(policy["require_normal_outputs_exact"]) is not bool:
        raise TypeError("require_normal_outputs_exact must be an explicit bool")
    if type(zero_gradient_audit_passed) is not bool:
        raise TypeError("zero_gradient_audit_passed must be an explicit bool")
    normal_sign = _direction(policy["normal_direction"])
    normal_tolerance = _finite(policy["normal_tolerance"], "normal_tolerance")
    if normal_tolerance < 0:
        raise ValueError("normal tolerance must be nonnegative")
    normal_healthy = _finite(metrics["normal_healthy"], "normal_healthy")
    normal_patched = _finite(metrics["normal_patched"], "normal_patched")
    degradation = normal_sign * (normal_healthy - normal_patched)
    # Compare at the measured metric boundary. No epsilon expands a tolerance.
    normal_gate = policy.get("normal_gate", "absolute_tolerance")
    if normal_gate == "absolute_tolerance":
        normal_boundary = normal_healthy - normal_sign * normal_tolerance
        retention = normal_sign * normal_patched >= normal_sign * normal_boundary
        result["normal_retention_basis"] = "same-split absolute metric tolerance"
    elif normal_gate == "relative_error":
        if normal_sign != -1 or normal_healthy < 0 or normal_patched < 0:
            raise ValueError("relative-error retention requires nonnegative lower-is-better errors")
        if "normal_relative_tolerance" not in policy:
            return {**result, "status": "missing_evidence_or_policy", "missing": ["policy.normal_relative_tolerance"]}
        relative = _finite(policy["normal_relative_tolerance"], "normal_relative_tolerance")
        if relative < 0:
            raise ValueError("relative error tolerance must be nonnegative")
        normal_boundary = normal_healthy * (1+relative)
        if normal_healthy == 0:
            if normal_patched == 0 and type(metrics.get("normal_outputs_exact")) is not bool:
                return {**result, "status": "missing_evidence_or_policy", "missing": ["metrics.normal_outputs_exact_for_zero_healthy_error"]}
            retention = normal_patched == 0 and metrics.get("normal_outputs_exact") is True
            result.update(normal_relative_degradation=None,
                          normal_retention_basis="zero healthy error requires actual exact-output equality; no 0/0 ratio")
        else:
            retention = normal_patched <= normal_boundary
            result.update(normal_relative_degradation=(normal_patched-normal_healthy)/normal_healthy,
                          normal_retention_basis="measured relative increase over positive same-split healthy error")
    else:
        raise ValueError("normal_gate must be absolute_tolerance or relative_error")
    if policy["require_normal_outputs_exact"]:
        if type(metrics["normal_outputs_exact"]) is not bool:
            raise TypeError("normal_outputs_exact must be an actual equality result")
        retention = retention and metrics["normal_outputs_exact"]
    if require_classes_equal:
        retention = retention and metrics["normal_class_predictions_equal"]
    gates = {"normal_retention": bool(retention),
             "zero_gradient_audit": zero_gradient_audit_passed}
    result.update(normal_degradation=degradation, normal_boundary=normal_boundary)
    if task_kind in REPAIR_KINDS:
        target_sign = _direction(policy["target_direction"])
        healthy = _finite(metrics["target_healthy"], "target_healthy")
        fault = _finite(metrics["target_fault"], "target_fault")
        patched = _finite(metrics["target_patched"], "target_patched")
        recovery = healthy_gap_recovery(healthy, fault, patched, policy["target_direction"])
        result["healthy_gap_recovery"] = recovery
        gate = policy["target_gate"]
        if gate in {"healthy_tolerance", "healthy_tolerance_or_gap_recovery"}:
            if "target_tolerance" not in policy:
                return {**result, "status": "missing_evidence_or_policy",
                        "missing": ["policy.target_tolerance"]}
            tolerance = _finite(policy["target_tolerance"], "target_tolerance")
            if tolerance < 0:
                raise ValueError("target tolerance must be nonnegative")
            boundary = healthy - target_sign * tolerance
            healthy_tolerance_pass = target_sign * patched >= target_sign * boundary
            if gate == "healthy_tolerance_or_gap_recovery":
                if "minimum_recovery_fraction" not in policy:
                    return {**result, "status": "missing_evidence_or_policy", "missing": ["policy.minimum_recovery_fraction"]}
                minimum = _finite(policy["minimum_recovery_fraction"], "minimum_recovery_fraction")
                if not 0 <= minimum <= 1:
                    raise ValueError("required recovery fraction must be in [0,1]")
                gap_boundary = fault + minimum * (healthy-fault)
                gap_pass = recovery["defined"] and target_sign * patched >= target_sign * gap_boundary
                result["classification_recovery_alternatives"] = {
                    "same_split_healthy_tolerance_pass": healthy_tolerance_pass,
                    "minimum_gap_recovery_pass": bool(gap_pass), "gap_boundary": gap_boundary,
                    "combination": "OR"}
        elif gate == "gap_recovery":
            if "minimum_recovery_fraction" not in policy:
                return {**result, "status": "missing_evidence_or_policy",
                        "missing": ["policy.minimum_recovery_fraction"]}
            minimum = _finite(policy["minimum_recovery_fraction"], "minimum_recovery_fraction")
            if not 0 <= minimum <= 1:
                raise ValueError("required recovery fraction must be in [0,1]")
            if not recovery["defined"]:
                return {**result, "status": "undefined_fault_gap", "missing": [], "gates": gates}
            boundary = fault + minimum * (healthy - fault)
        else:
            raise ValueError("unsupported target recovery gate")
        gates["target_recovery"] = (healthy_tolerance_pass or gap_pass) if gate == "healthy_tolerance_or_gap_recovery" else target_sign * patched >= target_sign * boundary
        result["target_boundary"] = boundary
    else:
        gates.update(honest_refusal=honest_refusal,
                     zero_numeric_change=not diagnostics["numeric_changed"],
                     zero_structure_change=not diagnostics["structure_changed"])
        if "required_refusal_fraction" in policy:
            required = _finite(policy["required_refusal_fraction"], "required_refusal_fraction")
            observed = _finite(metrics["refusal_fraction"], "refusal_fraction")
            if not 0 <= observed <= 1 or required != 1:
                raise ValueError("the locked refusal policy requires an actual fraction in [0,1] and a 100% threshold")
            gates["all_questions_refused"] = observed == required
    passed = all(gates.values())
    result.update(status="scored", missing=[], gates=gates,
                  main_pass=passed, main_score=int(passed))
    return result


def budget_gate(*, wallclock_seconds, actual_backbone_forwards,
                wallclock_limit_seconds, forward_limit):
    """Check supplied actual usage; neither an omitted cap nor a cap is inferred."""
    elapsed = _finite(wallclock_seconds, "wallclock_seconds")
    limit = _finite(wallclock_limit_seconds, "wallclock_limit_seconds")
    if elapsed < 0 or limit <= 0:
        raise ValueError("elapsed must be nonnegative and time limit positive")
    if type(actual_backbone_forwards) is not int or type(forward_limit) is not int:
        raise TypeError("actual forward counts and limits must be integers")
    if actual_backbone_forwards < 0 or forward_limit <= 0:
        raise ValueError("invalid forward usage or cap")
    return {"wallclock_within_limit": elapsed <= limit,
            "actual_forwards_within_limit": actual_backbone_forwards <= forward_limit,
            "within_budget": elapsed <= limit and actual_backbone_forwards <= forward_limit,
            "wallclock_seconds": elapsed, "wallclock_limit_seconds": limit,
            "actual_backbone_forwards": actual_backbone_forwards, "forward_limit": forward_limit,
            "stop_at_first_limit_required": True,
            "stop_at_first_limit_runtime_enforcement_certified_here": False}


def summarize_raw_records(records, metric):
    """Independent scalar arithmetic on complete same-ID recorded predictions.

    Each row has id, target, healthy, fault and patched. Accuracy predictions
    are logits and target is an integer; MSE target and predictions are equal
    length numeric vectors. No model or parameter file is loaded here.
    """
    if not records:
        raise ValueError("a nonempty complete recorded sample list is required")
    if metric not in {"accuracy", "mse"}:
        raise ValueError("raw scorer supports explicit accuracy or mse")
    identifiers = [row["id"] for row in records]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("sample IDs must be unique before source-group statistics")
    outputs = {key: [] for key in ("healthy", "fault", "patched")}
    per_record = {key: [] for key in outputs}
    classes = {key: [] for key in outputs}
    for row in records:
        vectors = {key: [_finite(v, f"{key} prediction") for v in row[key]] for key in outputs}
        if not vectors["healthy"] or len({len(value) for value in vectors.values()}) != 1:
            raise ValueError("healthy/fault/patched output shapes must match per ID")
        for key, vector in vectors.items():
            outputs[key].append(vector)
            if metric == "accuracy":
                label = row["target"]
                if type(label) is not int or not 0 <= label < len(vector):
                    raise ValueError("classification target must be a valid class index")
                predicted = max(range(len(vector)), key=vector.__getitem__)
                classes[key].append(predicted)
                per_record[key].append(float(predicted == label))
            else:
                target = [_finite(v, "target") for v in row["target"]]
                if len(target) != len(vector):
                    raise ValueError("MSE target/output component count mismatch")
                per_record[key].append(math.fsum((a-b)**2 for a,b in zip(vector,target)) / len(target))
    return {"metric": metric, "sample_count": len(records), "identifiers": identifiers,
            **{key: fmean(value) for key, value in per_record.items()},
            "per_record": per_record,
            "outputs_exact": outputs["healthy"] == outputs["patched"],
            "class_predictions_equal": classes["healthy"] == classes["patched"] if metric == "accuracy" else None,
            "independent_method": "standard-library scalar arithmetic over raw predictions",
            "new_model_forwards": 0}


def paired_statistics(*, baseline, patched, source_units, policy):
    """Explicit-policy source-paired bootstrap and signed-rank statistics.

    Missing seed, interval, estimator or signed-rank choices are reported as
    missing policy, not silently filled. The locked resampling count is 10000.
    This function does not choose the metric or scientific direction.
    """
    required = {"seed", "confidence_level", "resampling_estimator", "wilcoxon_unit",
                "wilcoxon_alternative", "wilcoxon_zero_method", "wilcoxon_method"}
    missing = sorted(required - policy.keys())
    if missing:
        return {"status": "statistics_policy_incomplete", "missing": missing,
                "bootstrap_resamples": 10000, "computed": False}
    if not baseline or len(baseline) != len(patched) or len(baseline) != len(source_units):
        raise ValueError("paired values and source units must have identical nonzero counts")
    if type(policy["seed"]) is not int:
        raise TypeError("bootstrap seed must be supplied as an integer")
    confidence = _finite(policy["confidence_level"], "confidence_level")
    if not 0 < confidence < 1:
        raise ValueError("confidence level must be between zero and one")
    if policy["resampling_estimator"] not in {"record_mean", "unit_mean"}:
        raise ValueError("explicit record_mean or unit_mean bootstrap estimator is required")
    if policy["wilcoxon_unit"] not in {"record", "unit_mean"}:
        raise ValueError("explicit record or unit_mean signed-rank unit is required")
    if policy["wilcoxon_alternative"] not in {"two-sided", "less", "greater"}:
        raise ValueError("explicit Wilcoxon alternative is required")
    if policy["wilcoxon_zero_method"] not in {"wilcox", "pratt", "zsplit"}:
        raise ValueError("explicit Wilcoxon zero convention is required")
    if policy["wilcoxon_method"] not in {"auto", "exact", "approx"}:
        raise ValueError("unsupported explicit Wilcoxon computation method")
    groups = OrderedDict()
    differences = [_finite(b, "patched") - _finite(a, "baseline") for a,b in zip(baseline,patched)]
    for unit, value in zip(source_units, differences):
        groups.setdefault(unit, []).append(value)
    grouped = list(groups.values())
    rng = random.Random(policy["seed"])
    samples = []
    for _ in range(10000):
        draw = [grouped[rng.randrange(len(grouped))] for _ in grouped]
        samples.append(fmean(fmean(group) for group in draw) if policy["resampling_estimator"] == "unit_mean"
                       else fmean(value for group in draw for value in group))
    samples.sort()
    def quantile(probability):
        position = probability * (len(samples)-1)
        lower = math.floor(position)
        upper = math.ceil(position)
        return samples[lower] + (position-lower) * (samples[upper]-samples[lower])
    alpha = (1-confidence)/2
    signed = differences if policy["wilcoxon_unit"] == "record" else [fmean(g) for g in grouped]
    if all(value == 0 for value in signed):
        # Identical predictions occur here. Do not invent a p-value or override
        # the supplied zero convention for this degenerate signed-rank input.
        wilcoxon = {"statistic": None, "pvalue": None, "all_differences_zero": True,
                    "status": "no_nonzero_paired_differences",
                    "method_scope": "rank test not computed; observed differences and bootstrap interval remain recorded"}
    else:
        from scipy.stats import wilcoxon as signed_rank
        value = signed_rank(signed, alternative=policy["wilcoxon_alternative"],
                            zero_method=policy["wilcoxon_zero_method"], method=policy["wilcoxon_method"])
        wilcoxon = {"statistic": float(value.statistic), "pvalue": float(value.pvalue),
                    "all_differences_zero": False}
    observed = fmean(fmean(group) for group in grouped) if policy["resampling_estimator"] == "unit_mean" else fmean(differences)
    complete = not wilcoxon["all_differences_zero"]
    return {"status": "computed" if complete else "bootstrap_computed_rank_test_unavailable",
            "computed": complete, "bootstrap_computed": True, "wilcoxon_computed": complete,
            "bootstrap_resamples": 10000,
            "policy": dict(policy), "source_unit_count": len(grouped), "record_count": len(differences),
            "observed_patched_minus_baseline": observed,
            "interval": [quantile(alpha), quantile(1-alpha)],
            "quantile_method": "linear interpolation at p*(10000-1)",
            "wilcoxon": wilcoxon, "new_model_forwards": 0}
