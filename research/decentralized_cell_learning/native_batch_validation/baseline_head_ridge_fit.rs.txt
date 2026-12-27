//! Native moments -> ridge -> Q24 head qualification on supplied fixed features.
//! The pass-through feature driver below is not a trained encoder invocation.
use std::io::Read;
use std::time::Instant;

use codex_hepta_neuron::*;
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
struct Request {
    encoder_digest: String,
    feature_schema_digest: String,
    normalization_digest: String,
    target_units_digest: String,
    generation: u64,
    feature_width: usize,
    action_ids: Vec<String>,
    lambda: f64,
    prior_parameters: Vec<f64>,
    cell_id: String,
    template_weights_q24: Vec<i64>,
    template_bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
    shards: Vec<Vec<Row>>,
    #[serde(default)]
    query_features_q24: Vec<Vec<i64>>,
}

struct SuppliedFeatures;

impl SharedEncoderDriver for SuppliedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = Vec::new();
    std::io::stdin().take(16_777_217).read_to_end(&mut input)?;
    if input.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    let request: Request = serde_json::from_slice(&input)?;
    if request.shards.is_empty()
        || request.shards.len() > 256
        || request.query_features_q24.len() > 4096
    {
        return Err("expected 1..256 shards and at most 4096 queries".into());
    }
    let actions = request
        .action_ids
        .iter()
        .map(StableId::new)
        .collect::<Result<Vec<_>, _>>()?;
    let prior = HeadRidgePriorV1::new(
        request.feature_width,
        actions.clone(),
        request.lambda,
        request.prior_parameters,
    )?;
    let contract = HeadLearningContractV1 {
        encoder_digest: request.encoder_digest.parse()?,
        feature_schema_digest: request.feature_schema_digest.parse()?,
        normalization_digest: request.normalization_digest.parse()?,
        target_units_digest: request.target_units_digest.parse()?,
        objective_digest: head_ridge_objective_digest_v1(),
        prior_digest: prior.digest(),
        generation: Generation::new(request.generation)?,
        feature_width: request.feature_width,
        action_ids: actions,
    };
    let cell_id = StableId::new(request.cell_id)?;
    let head_digest = canonical_cell_head_digest_v1(
        &cell_id,
        contract.generation,
        contract.encoder_digest,
        contract.feature_width,
        contract.action_ids.len(),
        &request.template_weights_q24,
        &request.template_bias_q24,
        request.abstain_threshold_q24,
    );
    let template = CellHeadV1::new(
        cell_id.clone(),
        contract.generation,
        contract.encoder_digest,
        head_digest,
        contract.feature_width,
        contract.action_ids.len(),
        request.template_weights_q24,
        request.template_bias_q24,
        request.abstain_threshold_q24,
    )?;
    let aggregation_start = Instant::now();
    let mut statistics: Option<HeadStatisticsV1> = None;
    for shard in request.shards {
        let rows = shard
            .into_iter()
            .map(|row| {
                Ok(HeadTrainingRowV1 {
                    sample_id: row.sample_id.parse()?,
                    features_q24: row.features_q24,
                    targets_q24: row.targets_q24,
                })
            })
            .collect::<Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
        let next = HeadStatisticsV1::from_rows(contract.clone(), &rows)?;
        statistics = Some(match statistics {
            None => next,
            Some(current) => current.merge_exact(&next)?,
        });
    }
    let statistics = statistics.ok_or("no statistics")?;
    let aggregation_elapsed_nanos = aggregation_start.elapsed().as_nanos();
    let fit_start = Instant::now();
    let fit = compile_head_ridge_v1(&statistics, &prior, &template)?;
    let fit_elapsed_nanos = fit_start.elapsed().as_nanos();
    let query_start = Instant::now();
    let mut driver = SharedEncoderOwnerV1::new(
        contract.encoder_digest,
        contract.generation,
        SuppliedFeatures,
    )?;
    let mut predictions = Vec::new();
    for (index, features) in request.query_features_q24.into_iter().enumerate() {
        let query = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("ridge:query:{index}"))?,
            generation: contract.generation,
            encoder_digest: contract.encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let batch = driver.encode_for_cells(&query, std::slice::from_ref(&cell_id))?;
        predictions.push(fit.head.evaluate(&batch)?.action_logits_q24.to_vec());
    }
    let query_elapsed_nanos = query_start.elapsed().as_nanos();
    println!(
        "{}",
        serde_json::json!({
            "profile": "hepta.head-ridge.qualification.v1",
            "source_head_digest": fit.source_head_digest.to_string(),
            "head_digest": fit.head.head_digest().to_string(),
            "contract_digest": fit.contract_digest.to_string(),
            "sample_count": fit.sample_count,
            "parameters_f64": fit.parameters_f64,
            "weights_q24": fit.head.weights_q24(),
            "bias_q24": fit.head.bias_q24(),
            "maximum_scaled_normal_equation_residual": fit.maximum_scaled_normal_equation_residual,
            "maximum_parameter_quantization_error": fit.maximum_parameter_quantization_error,
            "feature_box_output_quantization_error_bound": fit.feature_box_output_quantization_error_bound,
            "aggregation_elapsed_nanos": aggregation_elapsed_nanos,
            "fit_elapsed_nanos": fit_elapsed_nanos,
            "query_elapsed_nanos": query_elapsed_nanos,
            "query_action_scores_q24": predictions,
        })
    );
    Ok(())
}
