//! Emit real HeadStatisticsV1 and anchored solver output for an independent oracle.
use codex_hepta_neuron::AnchoredHeadPriorV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::anchored_head_ridge_objective_v1;
use codex_hepta_neuron::solve_anchored_head_ridge_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let q = 1_i64 << 24;
    let actions = vec![StableId::new("add")?, StableId::new("remove")?];
    let anchor = vec![q / 4, -q / 2, 3 * q / 4, -q, q / 2, 0];
    let prior =
        AnchoredHeadPriorV1::new(/*feature_width*/ 2, actions.clone(), q, anchor.clone())?;
    let contract = HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"fixed-encoder"),
        feature_schema_digest: Digest32::of_bytes(b"two-feature-layout"),
        normalization_digest: Digest32::of_bytes(b"identity"),
        target_units_digest: Digest32::of_bytes(b"action-utility:q24"),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation: Generation::new(/*value*/ 1)?,
        feature_width: 2,
        action_ids: actions,
    };
    let inputs = [[-1, 0], [0, 1], [2, -1], [1, 2]];
    let targets = [[1, 2], [2, -1], [3, 0], [-1, 3]];
    let rows: Vec<_> = inputs
        .iter()
        .zip(targets)
        .enumerate()
        .map(|(i, (x, y))| HeadTrainingRowV1 {
            sample_id: Digest32::of_bytes(&(i as u64).to_be_bytes()),
            features_q24: x.iter().map(|v| v * q).collect(),
            targets_q24: y.iter().map(|v| v * q).collect(),
        })
        .collect();
    let left = HeadStatisticsV1::from_rows(contract.clone(), &rows[..2])?;
    let right = HeadStatisticsV1::from_rows(contract.clone(), &rows[2..])?;
    let merged = left.merge_exact(&right)?;
    let central = HeadStatisticsV1::from_rows(contract, &rows)?;
    if merged != central {
        return Err("merged statistics differ from centralized rows".into());
    }
    let solved = solve_anchored_head_ridge_v1(&merged, &prior, 8 * q as u64)?;
    println!(
        "{}",
        serde_json::to_string_pretty(&serde_json::json!({
            "schema": "hepta.head-ridge.probe.v1",
            "feature_width": 2,
            "action_count": 2,
            "action_ids": ["add", "remove"],
            "inputs": inputs,
            "rows": rows.iter().map(|r| serde_json::json!({"sample_id": r.sample_id.to_string(), "features_q24": r.features_q24, "targets_q24": r.targets_q24})).collect::<Vec<_>>(),
            "targets": targets,
            "lambda_q24": q,
            "anchor_q24": anchor,
            "maximum_delta_l2_q24": 8 * q as u64,
            "sample_count": merged.sample_count(),
            "gram_q48": merged.gram_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "rhs_q48": merged.rhs_q48().iter().map(ToString::to_string).collect::<Vec<_>>(),
            "contract_digest": solved.contract_digest.to_string(),
            "statistics_digest": solved.statistics_digest.to_string(),
            "candidate_digest": solved.candidate_digest.to_string(),
            "weights_q24": solved.action_parameters_q24,
            "maximum_relative_solve_residual": solved.maximum_relative_solve_residual,
            "normal_residual_q72": solved.normal_residual_q72.iter().map(ToString::to_string).collect::<Vec<_>>(),
            "edit_squared_l2_q48": solved.edit_squared_l2_q48.to_string(),
            "merged_equals_centralized": true
        }))?
    );
    Ok(())
}
