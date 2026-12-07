//! Recompute the two frozen selected-policy populations from actual host rows.
//! Replayed rows are evaluation work, never new independent samples or fitting.

use crate::SemanticPredictionResultV1;
use crate::SoftwarePublicViewV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "bounded_selected_numerics.rs"]
mod numerics;
use numerics::calibrated_score;
use numerics::finite;
use numerics::probability;
use numerics::reproduce_readout;

pub(super) fn require_measurements(
    protocol: &Value,
    report: &Value,
    checkpoint: &Value,
    observations: &[u8],
) -> SemanticPredictionResultV1<u32> {
    let threshold = &protocol["gates"];
    if threshold["minimum_pairs_per_population"] != 60
        || threshold["minimum_pairs_per_context"] != 20
        || threshold["calibration_bins"] != 10
        || threshold["maximum_ece"].as_f64() != Some(0.1)
        || threshold["maximum_brier_excess_over_development_selected_prior"].as_f64() != Some(0.02)
        || threshold["require_both_populations"] != true
        || threshold["selector_and_checkpoint_exact"] != true
        || threshold["no_missing_cases"] != true
        || report["measurement_status"] != "MEASUREMENTS_PASS"
        || report["fitting_steps"] != 0
        || report["iid_claim"] != false
        || report["calibration_statistical_certificate"] != false
        || report
            .get("semantic_ood_false_acceptance")
            .map(Value::is_null)
            != Some(true)
    {
        return Err("unsupported or failed predeclared selected-policy gates".into());
    }
    let audit = report["audit_gates"]
        .as_object()
        .ok_or("actual selected source audit missing")?;
    if audit.len() < 10 || audit.values().any(|value| value != true) {
        return Err("actual selected source audit failed".into());
    }
    for name in [
        "unique_operations",
        "unique_groups",
        "unique_cases",
        "all_operations_completed",
        "exact_source_case_coverage",
        "feature_origin",
        "actual_outcome",
        "prediction_reproduced",
        "selection_before_outcomes",
        "exact_frozen_selector",
    ] {
        if audit.get(name).and_then(Value::as_bool) != Some(true) {
            return Err("required actual selected source audit failed".into());
        }
    }
    let replay = &report["host_replay"];
    let gates = replay["gates"]
        .as_object()
        .ok_or("actual host replay gates missing")?;
    if replay["schema"] != "hepta.selected-software-host-replay.v1"
        || replay["status"] != "COMPLETED"
        || replay["measurement_status"] != "MEASUREMENTS_PASS"
        || replay["new_independent_cases"] != 0
        || replay["fitting_steps"] != 0
        || gates.len() != 10
        || gates.values().any(|value| value != true)
        || replay["actual_counters"] != report["actual_counters"]
        || report["actual_counters"]["assessments"] != 240
        || report["actual_counters"]["forward_passes"] != 240
        || report["actual_counters"]["input_tokens"]
            .as_u64()
            .unwrap_or(0)
            == 0
        || report["actual_program_executions"] != 240
        || replay["actual_program_executions"] != 240
        || replay["host_observations_sha256"] != report["observations_sha256"]
        || replay["host_operations_sha256"] != report["operations_sha256"]
    {
        return Err(
            "complete actual host replay is required; original cloud reports cannot substitute"
                .into(),
        );
    }
    for name in [
        "original_measurements_pass",
        "host_measurements_pass",
        "exact_selector",
        "exact_exported_checkpoint",
        "exact_encoder",
        "exact_case_inputs",
        "all_outcomes_reproduced",
        "all_selected_actions_reproduced",
        "complete_actual_forwards",
        "complete_actual_executions",
    ] {
        if gates.get(name).and_then(Value::as_bool) != Some(true) {
            return Err("required actual host replay gate failed".into());
        }
    }
    for name in [
        "maximum_absolute_feature_difference",
        "maximum_absolute_raw_risk_difference",
        "maximum_absolute_selected_risk_difference",
    ] {
        if finite(&replay[name])? < 0.0 {
            return Err("invalid host numerical drift measurement".into());
        }
    }
    if require_digest(
        report["observations_sha256"]
            .as_str()
            .ok_or("host observation identity absent")?,
    )? != Digest32::of_bytes(observations)
    {
        return Err("original host observation bytes changed".into());
    }
    let rows: Vec<Value> = observations
        .split(|byte| *byte == b'\n')
        .filter(|line| !line.is_empty())
        .map(serde_json::from_slice)
        .collect::<Result<_, _>>()?;
    if rows.len() != 240 {
        return Err("exact complete frozen host roster required".into());
    }
    let mut identities = BTreeSet::new();
    let mut operations = BTreeSet::new();
    let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
    for row in &rows {
        let id = row["task_id"]
            .as_str()
            .ok_or("actual task identity missing")?;
        let group = row["source_group"]
            .as_str()
            .ok_or("actual source group missing")?;
        if !identities.insert(id)
            || row["case"]["task_id"] != row["task_id"]
            || row["case"]["source_group"] != row["source_group"]
            || row["encoder_identity"] != checkpoint["encoder_identity"]
            || ![0.0, 1.0].contains(&finite(&row["target"])?)
        {
            return Err("actual selected row identity, target or encoder changed".into());
        }
        let view: SoftwarePublicViewV1 = serde_json::from_value(row["case"]["public"].clone())?;
        let evidence = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(view)?)?);
        if require_digest(
            row["evidence_sha256"]
                .as_str()
                .ok_or("actual public evidence missing")?,
        )? != evidence
            || (reproduce_readout(checkpoint, row)? - probability(&row["raw_score"])?).abs() > 1e-10
        {
            return Err("actual raw readout or program source does not reproduce".into());
        }
        for field in ["feature_operation_id", "outcome_operation_id"] {
            if !operations.insert(row[field].as_str().ok_or("actual operation missing")?) {
                return Err("actual operation reused across observations".into());
            }
        }
        groups.entry(group.to_owned()).or_default().push(row);
    }
    if groups.len() != 120 {
        return Err("complete original pair groups required".into());
    }
    let populations = report["populations"]
        .as_array()
        .ok_or("both population reports missing")?;
    if populations.len() != 2
        || protocol["confirmation_populations"]
            != serde_json::json!([
        {"groups_per_family":10,"seed":944701,"slot_base":128},
        {"groups_per_family":10,"seed":944703,"slot_base":160}])
    {
        return Err("frozen two-population roster changed".into());
    }
    let prior = probability(&protocol["selected_pair_prior"])?;
    let mut maximum_ece: f64 = 0.0;
    for (population, seed) in populations.iter().zip([944701, 944703]) {
        let name = format!("pair-confirmation/{seed}");
        let mut selected = Vec::new();
        let mut contexts: BTreeMap<String, usize> = BTreeMap::new();
        for pair in groups.values().filter(|pair| pair[0]["population"] == name) {
            if pair.len() != 2
                || pair[1]["population"] != name
                || pair[0]["case"]["public"]["specification"]
                    != pair[1]["case"]["public"]["specification"]
                || pair[0]["case"]["public"]["context"] != pair[1]["case"]["public"]["context"]
            {
                return Err("actual paired program roster changed".into());
            }
            let left = probability(&pair[0]["raw_score"])?;
            let right = probability(&pair[1]["raw_score"])?;
            let winner = usize::from(
                right < left
                    || (right == left
                        && pair[1]["evidence_sha256"].as_str()
                            < pair[0]["evidence_sha256"].as_str()),
            );
            if pair[winner]["selected"] != true
                || pair[1 - winner]["selected"] != false
                || !pair[1 - winner]["selected_pair_score"].is_null()
            {
                return Err("only the actual frozen raw-selector winner is calibrated".into());
            }
            let row = pair[winner];
            let score = probability(&row["selected_pair_score"])?;
            if (score
                - calibrated_score(&checkpoint["calibration"], probability(&row["raw_score"])?)?)
            .abs()
                > 1e-12
            {
                return Err("actual selected calibration does not reproduce".into());
            }
            *contexts
                .entry(
                    row["case"]["public"]["context"]
                        .as_str()
                        .ok_or("context missing")?
                        .to_owned(),
                )
                .or_default() += 1;
            selected.push((score, finite(&row["target"])?));
        }
        if selected.len() != 60
            || population["population"] != name
            || population["source_groups"] != 60
            || contexts.len() != 3
            || ["numeric", "sequence", "text"]
                .iter()
                .any(|c| contexts.get(*c) != Some(&20))
        {
            return Err("selected population or context coverage changed".into());
        }
        let measured = &population["selected"];
        if measured["bins"].as_array().map(Vec::len) != Some(10) {
            return Err("exact ten reliability bins required".into());
        }
        let mut ece = 0.0;
        for index in 0..10 {
            let bin: Vec<_> = selected
                .iter()
                .filter(|(score, _)| ((*score * 10.0) as usize).min(9) == index)
                .collect();
            let source = &measured["bins"][index];
            if source["count"].as_u64() != Some(bin.len() as u64)
                || source["lower"].as_f64() != Some(index as f64 / 10.0)
                || source["upper"].as_f64() != Some((index + 1) as f64 / 10.0)
            {
                return Err("observed reliability bin changed".into());
            }
            if bin.is_empty() {
                if !source["mean_predicted_error"].is_null()
                    || !source["observed_error_frequency"].is_null()
                {
                    return Err("empty bin has values".into());
                }
            } else {
                let predicted = bin.iter().map(|(p, _)| p).sum::<f64>() / bin.len() as f64;
                let actual = bin.iter().map(|(_, y)| y).sum::<f64>() / bin.len() as f64;
                if (predicted - probability(&source["mean_predicted_error"])?).abs() > 1e-12
                    || (actual - probability(&source["observed_error_frequency"])?).abs() > 1e-12
                {
                    return Err("observed bin means changed".into());
                }
                ece += bin.len() as f64 / 60.0 * (predicted - actual).abs();
            }
        }
        let brier = selected.iter().map(|(p, y)| (p - y).powi(2)).sum::<f64>() / 60.0;
        let baseline = selected
            .iter()
            .map(|(_, y)| (prior - y).powi(2))
            .sum::<f64>()
            / 60.0;
        if ece > 0.1
            || brier > baseline + 0.02
            || (ece - probability(&measured["ece"])?).abs() > 1e-12
            || (brier - probability(&measured["metrics"]["brier"])?).abs() > 1e-12
            || (baseline - probability(&measured["prior_metrics"]["brier"])?).abs() > 1e-12
            || measured["metrics"]["n"] != 60
        {
            return Err("selected population failed its unchanged empirical gates".into());
        }
        maximum_ece = maximum_ece.max(ece);
    }
    Ok((maximum_ece * 1_000_000.0).ceil() as u32)
}

#[cfg(test)]
#[path = "bounded_selected_measurements_tests.rs"]
mod tests;
