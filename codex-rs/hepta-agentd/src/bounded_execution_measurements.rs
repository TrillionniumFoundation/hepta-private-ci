//! Independent checks of the frozen empirical readiness thresholds.

use crate::SemanticPredictionResultV1;
use serde_json::Value;

fn count(value: &Value) -> SemanticPredictionResultV1<u64> {
    value
        .as_u64()
        .ok_or_else(|| "readiness count absent or invalid".into())
}
fn probability(value: &Value) -> SemanticPredictionResultV1<f64> {
    let value = value.as_f64().ok_or("readiness probability absent")?;
    if !value.is_finite() || !(0.0..=1.0).contains(&value) {
        return Err("invalid finite readiness probability".into());
    }
    Ok(value)
}

pub(crate) fn require_measurements(
    policy: &Value,
    report: &Value,
) -> SemanticPredictionResultV1<u32> {
    if policy["schema"] != "hepta.bounded-software-readiness-policy.v1"
        || policy["purpose"] != "bounded_registered_software_execution"
        || policy["minimum_heldout_rows"] != 60
        || policy["minimum_source_groups"] != 12
        || policy["minimum_source_groups_per_context"] != 4
        || policy["maximum_missing_or_failed_observations"] != 0
        || policy["calibration_bins"] != 10
        || policy["maximum_measured_ece_ppm"] != 100000
        || policy["maximum_brier_excess_over_training_prior"].as_f64() != Some(0.02)
        || policy["required_contexts"] != serde_json::json!(["numeric", "sequence", "text"])
        || report["schema"] != "hepta.software-finite-qualification.v1"
        || report["status"] != "FINITE_MEASUREMENTS"
    {
        return Err("unsupported frozen bounded-execution measurement contract".into());
    }
    let authority = policy["authority"]
        .as_object()
        .ok_or("readiness authority statement absent")?;
    if authority.len() != 4
        || [
            "effect_permission",
            "model_update_permission",
            "artifact_adoption_permission",
            "eligible_for_independent_selection",
        ]
        .iter()
        .any(|key| authority.get(*key).and_then(Value::as_bool) != Some(false))
    {
        return Err(
            "bounded readiness cannot grant effect, model update, adoption or selection".into(),
        );
    }
    let audit = report["original_audit"]
        .as_object()
        .ok_or("actual source audit absent")?;
    if audit.is_empty()
        || audit.get("all_gates_pass").and_then(Value::as_bool) != Some(true)
        || audit.values().any(|v| v.as_bool() != Some(true))
    {
        return Err("original actual-model source audit did not pass".into());
    }
    let rows = count(&report["heldout_rows"])?;
    let groups = count(&report["source_groups"])?;
    if !(60..=65536).contains(&rows) || groups < 12 || groups > rows {
        return Err("insufficient bounded held-out qualification population".into());
    }
    let replay = &report["host_replay"];
    if replay["schema"] != "hepta.frozen-software-host-replay.v1"
        || replay["new_independent_cases"] != 0
        || replay["actual_feature_and_outcome_linkage"] != true
        || replay["all_targets_reproduced"] != true
        || replay["actual_counters"]["assessments"].as_u64() != Some(rows)
        || replay["actual_counters"]["forward_passes"].as_u64() != Some(rows)
    {
        return Err("original cloud measurements do not replace actual frozen host replay".into());
    }
    for key in [
        "original_qualification_sha256",
        "original_observations_sha256",
        "checkpoint_sha256",
        "source_plan_sha256",
        "actual_operations_sha256",
    ] {
        crate::cell_semantic_wire::require_digest(
            replay[key]
                .as_str()
                .ok_or("host replay source identity absent")?,
        )?;
    }
    for context in ["numeric", "sequence", "text"] {
        if count(&report["source_groups_per_context"][context])? < 4 {
            return Err("missing held-out context coverage".into());
        }
    }
    let observations = &report["observation_status"];
    let planned = count(&observations["planned_cases"])?;
    if planned < rows
        || count(&observations["observed_cases"])? != planned
        || count(&observations["attempted_cases"])? != planned
        || count(&observations["failed_cases"])? != 0
        || count(&observations["not_run_cases"])? != 0
    {
        return Err("incomplete or failed actual qualification observations".into());
    }
    let calibration = &report["calibration"];
    let bins = calibration["bins"]
        .as_array()
        .ok_or("original reliability bins missing")?;
    if bins.len() != 10 {
        return Err("frozen ten-bin calibration required".into());
    }
    let mut total = 0;
    let mut ece = 0.0;
    let mut errors = 0.0;
    for (index, bin) in bins.iter().enumerate() {
        if bin["lower"].as_f64() != Some(index as f64 / 10.0)
            || bin["upper"].as_f64() != Some((index + 1) as f64 / 10.0)
        {
            return Err("calibration bin boundaries changed".into());
        }
        let n = count(&bin["count"])?;
        if n > rows {
            return Err("calibration bin exceeds the observed population".into());
        }
        total += n;
        if n == 0 {
            if !bin["mean_predicted_error"].is_null() || !bin["observed_error_frequency"].is_null()
            {
                return Err("empty calibration bin contains observations".into());
            }
        } else {
            let predicted = probability(&bin["mean_predicted_error"])?;
            let observed = probability(&bin["observed_error_frequency"])?;
            ece += n as f64 / rows as f64 * (predicted - observed).abs();
            errors += n as f64 * observed;
        }
    }
    if total != rows
        || (ece - probability(&calibration["ece"])?).abs() > 1e-12
        || ece > 0.1
        || count(&calibration["measured_ece_ppm"])? > 100000
        || (count(&calibration["measured_ece_ppm"])? as f64 - ece * 1_000_000.0).abs() > 0.500001
    {
        return Err(
            "held-out calibration exceeded the frozen threshold or original bins changed".into(),
        );
    }
    let brier = probability(&calibration["metrics"]["brier"])?;
    let prior = probability(&report["training_prior_baseline"]["score"])?;
    let prior_brier =
        probability(&report["training_prior_baseline"]["confirmation_metrics"]["brier"])?;
    let actual_prior_brier =
        (errors * (1.0 - prior).powi(2) + (rows as f64 - errors) * prior.powi(2)) / rows as f64;
    if (actual_prior_brier - prior_brier).abs() > 1e-12
        || brier > prior_brier + 0.02
        || count(&calibration["metrics"]["n"])? != rows
        || report["semantic_ood"]["status"] != "NOT_MEASURED"
        || report["semantic_ood"]
            .get("measured_false_acceptance_ppm")
            .map(Value::is_null)
            != Some(true)
    {
        return Err("readiness baseline/empirical Brier or OOD semantics failed".into());
    }
    let grouped = report["per_source_group"]
        .as_array()
        .ok_or("source-group measurements absent")?;
    if grouped.len() as u64 != groups {
        return Err("source group coverage changed".into());
    }
    let mut group_rows = 0;
    let mut group_brier = 0.0;
    let mut identities = std::collections::BTreeSet::new();
    for group in grouped {
        let n = count(&group["n"])?;
        if n == 0
            || n > rows
            || !identities.insert(
                group["source_group"]
                    .as_str()
                    .ok_or("source group identity absent")?,
            )
        {
            return Err("source group repeated or empty".into());
        }
        group_rows += n;
        group_brier += n as f64 * probability(&group["brier"])?;
    }
    if identities.len() as u64 != groups
        || group_rows != rows
        || (group_brier / rows as f64 - brier).abs() > 1e-12
    {
        return Err("held-out grouped Brier/counts disagree with original measurements".into());
    }
    Ok(count(&calibration["measured_ece_ppm"])? as u32)
}
