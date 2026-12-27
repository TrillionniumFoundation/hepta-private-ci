//! Qualification-only JSON adapters. Supplied features are not a learned encoder.
use std::collections::BTreeSet;
use std::io::Read;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    sample_id: String,
    features_q24: Vec<i64>,
    targets_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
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

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BatchRequest {
    pub heads: Vec<Request>,
    #[serde(default)]
    pub query_features_q24: Vec<Vec<i64>>,
}

pub fn read_request<T: DeserializeOwned>(input: impl Read) -> Result<T> {
    let mut bytes = Vec::new();
    input.take(16_777_217).read_to_end(&mut bytes)?;
    if bytes.len() > 16_777_216 {
        return Err("input exceeds 16 MiB".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}

#[derive(Default)]
struct SuppliedFeatures {
    invocations: usize,
}

impl SharedEncoderDriver for SuppliedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.invocations += 1;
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

struct FittedHead {
    fit: HeadRidgeCandidateV1,
    aggregation_elapsed_nanos: u128,
    fit_elapsed_nanos: u128,
}

fn fit_head(request: Request) -> Result<FittedHead> {
    if request.shards.is_empty() || request.shards.len() > 256 {
        return Err("expected 1..256 shards per head".into());
    }
    let actions = request
        .action_ids
        .iter()
        .map(StableId::new)
        .collect::<std::result::Result<Vec<_>, _>>()?;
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
        cell_id,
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
            .collect::<std::result::Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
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
    Ok(FittedHead {
        fit,
        aggregation_elapsed_nanos,
        fit_elapsed_nanos: fit_start.elapsed().as_nanos(),
    })
}

/// Preserve the single-head wire response while sharing its implementation.
pub fn run_single(mut request: Request) -> Result<Value> {
    let queries = std::mem::take(&mut request.query_features_q24);
    let mut batch = run_batch(BatchRequest {
        heads: vec![request],
        query_features_q24: queries,
    })?;
    let mut head = batch["heads"][0].take();
    head.as_object_mut()
        .ok_or("invalid qualification response")?
        .remove("cell_id");
    head["query_elapsed_nanos"] = batch["query_elapsed_nanos"].take();
    Ok(head)
}

/// All accepted heads share one immutable feature artifact per query.
pub fn run_batch(request: BatchRequest) -> Result<Value> {
    if !(1..=16).contains(&request.heads.len()) || request.query_features_q24.len() > 4096 {
        return Err("expected 1..16 heads and at most 4096 shared queries".into());
    }
    let representations = request
        .heads
        .iter()
        .map(|head| {
            Ok((
                head.encoder_digest.parse::<Digest32>()?,
                head.feature_schema_digest.parse::<Digest32>()?,
                head.normalization_digest.parse::<Digest32>()?,
                head.target_units_digest.parse::<Digest32>()?,
                head.generation,
                head.feature_width,
            ))
        })
        .collect::<std::result::Result<Vec<_>, codex_hepta_types::DigestParseError>>()?;
    if representations
        .iter()
        .any(|item| *item != representations[0])
    {
        return Err("batch representation/target contract mismatch".into());
    }
    let cell_ids = request
        .heads
        .iter()
        .map(|head| StableId::new(&head.cell_id))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    if cell_ids.iter().collect::<BTreeSet<_>>().len() != cell_ids.len() {
        return Err("duplicate batch cell_id".into());
    }
    if request
        .heads
        .iter()
        .any(|head| !head.query_features_q24.is_empty())
    {
        return Err("batch heads cannot contain per-head queries".into());
    }
    if request.query_features_q24.iter().any(|features| {
        features.len() != representations[0].5
            || features
                .iter()
                .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
    }) {
        return Err("invalid shared query feature width or range".into());
    }
    let fitted = request
        .heads
        .into_iter()
        .map(fit_head)
        .collect::<Result<Vec<_>>>()?;
    let query_start = Instant::now();
    let mut owner = SharedEncoderOwnerV1::new(
        fitted[0].fit.head.encoder_digest(),
        fitted[0].fit.head.generation(),
        SuppliedFeatures::default(),
    )?;
    let mut predictions: Vec<Vec<Vec<i64>>> = fitted
        .iter()
        .map(|_| Vec::with_capacity(request.query_features_q24.len()))
        .collect();
    let mut head_evaluations = 0_usize;
    for (index, features) in request.query_features_q24.into_iter().enumerate() {
        let query = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("ridge:query:{index}"))?,
            generation: owner.generation(),
            encoder_digest: owner.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let shared = owner.encode_for_cells(&query, &cell_ids)?;
        for (head, scores) in fitted.iter().zip(&mut predictions) {
            scores.push(head.fit.head.evaluate(&shared)?.action_logits_q24.to_vec());
            head_evaluations += 1;
        }
    }
    let query_elapsed_nanos = query_start.elapsed().as_nanos();
    let encoder_invocations = owner.into_driver().invocations;
    let heads: Vec<_> = fitted.into_iter().zip(predictions).map(|(head, scores)| {
        let fit = head.fit;
        serde_json::json!({
            "profile": "hepta.head-ridge.qualification.v1",
            "cell_id": fit.head.cell_id().to_string(),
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
            "aggregation_elapsed_nanos": head.aggregation_elapsed_nanos,
            "fit_elapsed_nanos": head.fit_elapsed_nanos,
            "query_action_scores_q24": scores,
        })
    }).collect();
    Ok(serde_json::json!({
        "profile": "hepta.head-ridge.batch-qualification.v1",
        "heads": heads,
        "query_elapsed_nanos": query_elapsed_nanos,
        "encoder_invocations": encoder_invocations,
        "head_evaluations": head_evaluations,
    }))
}
