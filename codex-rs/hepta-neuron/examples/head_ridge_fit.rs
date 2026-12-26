//! Research JSON caller for real bounded moments, ridge fitting and CellHead bytes.
use std::io::Read;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::fit_cell_head_ridge_v1;
use codex_hepta_neuron::ridge_objective_digest_v1;
use codex_hepta_neuron::ridge_prior_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    sample_id: String,
    features_q24: Vec<i64>,
    targets_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    cell_id: String,
    generation: u64,
    encoder_digest: String,
    feature_schema_digest: String,
    normalization_digest: String,
    target_units_digest: String,
    action_ids: Vec<String>,
    feature_width: usize,
    prior_weights_q24: Vec<i64>,
    prior_bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
    regularization_q24: u64,
    shards: Vec<Vec<Row>>,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    std::io::stdin().take(16_777_217).read_to_end(&mut bytes)?;
    if bytes.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let input: Input = serde_json::from_slice(&bytes)?;
    if input.shards.is_empty() || input.shards.len() > 256 {
        return Err("expected 1..256 disjoint shards".into());
    }
    let id = StableId::new(input.cell_id)?;
    let generation = Generation::new(input.generation)?;
    let encoder: Digest32 = input.encoder_digest.parse()?;
    let actions: Vec<_> = input
        .action_ids
        .into_iter()
        .map(StableId::new)
        .collect::<Result<_, _>>()?;
    let digest = canonical_cell_head_digest_v1(
        &id,
        generation,
        encoder,
        input.feature_width,
        actions.len(),
        &input.prior_weights_q24,
        &input.prior_bias_q24,
        input.abstain_threshold_q24,
    );
    let prior = CellHeadV1::new(
        id,
        generation,
        encoder,
        digest,
        input.feature_width,
        actions.len(),
        input.prior_weights_q24,
        input.prior_bias_q24,
        input.abstain_threshold_q24,
    )?;
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: input.feature_schema_digest.parse()?,
        normalization_digest: input.normalization_digest.parse()?,
        target_units_digest: input.target_units_digest.parse()?,
        objective_digest: ridge_objective_digest_v1(input.regularization_q24)?,
        prior_digest: ridge_prior_digest_v1(&prior, &actions)?,
        generation,
        feature_width: input.feature_width,
        action_ids: actions,
    };
    let mut statistics: Option<HeadStatisticsV1> = None;
    for shard in input.shards {
        let rows: Vec<_> = shard
            .into_iter()
            .map(|row| {
                Ok(HeadTrainingRowV1 {
                    sample_id: row.sample_id.parse()?,
                    features_q24: row.features_q24,
                    targets_q24: row.targets_q24,
                })
            })
            .collect::<Result<_, codex_hepta_types::DigestParseError>>()?;
        let next = HeadStatisticsV1::from_rows(contract.clone(), &rows)?;
        statistics = Some(match statistics {
            None => next,
            Some(current) => current.merge_exact(&next)?,
        });
    }
    let statistics = statistics.ok_or("no statistics")?;
    let fit = fit_cell_head_ridge_v1(&statistics, &prior, input.regularization_q24)?;
    println!(
        "{}",
        serde_json::json!({
            "profile": "hepta.head-ridge.offline-research.v1",
            "head_digest": fit.head.head_digest().to_string(),
            "contract_digest": fit.contract_digest.to_string(),
            "sample_count": fit.sample_count,
            "weights_q24": fit.head.weights_q24(),
            "bias_q24": fit.head.bias_q24(),
            "quantized_normal_residual": fit.quantized_normal_residual,
        "exact_normal_residual_q72": fit.exact_normal_residual_q72.iter().map(ToString::to_string).collect::<Vec<_>>(),
        "objective_gap_upper_bound": fit.objective_gap_upper_bound,
            "quantization_output_bound_q24": fit.quantization_output_bound_q24,
            "training_or_publication_permission": false,
        })
    );
    Ok(())
}
