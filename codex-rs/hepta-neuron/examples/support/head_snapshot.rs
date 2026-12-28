//! Closed snapshot wire adapter for the existing Cell and shared feature owners.

use std::collections::BTreeSet;
use std::error::Error;
use std::time::Instant;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

const REQUEST_PROFILE: &str = "hepta.cell-head.snapshot-evaluation.request.v1";
const OUTPUT_PROFILE: &str = "hepta.cell-head.snapshot-evaluation.v1";
const MAX_QUERIES: usize = 4096;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HeadSnapshot {
    cell_id: String,
    generation: u64,
    encoder_digest: String,
    head_digest: String,
    input_width: usize,
    action_width: usize,
    action_ids: Vec<String>,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Query {
    task_id: String,
    feature_digest: String,
    features_q24: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profile: String,
    feature_schema_digest: String,
    normalization_digest: String,
    target_units_digest: String,
    head: HeadSnapshot,
    queries: Vec<Query>,
}

/// Explicit pass-through of the supplied feature representation.
/// The shared owner still validates request, output and feature bindings.
struct SuppliedFeatures {
    invocations: u64,
}

impl SharedEncoderDriver for SuppliedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.invocations = self
            .invocations
            .checked_add(1)
            .ok_or(SharedEncoderDriverError::Rejected)?;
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

fn canonical_nonzero_digest(raw: &str) -> Result<Digest32, Box<dyn Error>> {
    let digest: Digest32 = raw.parse()?;
    if digest.is_zero() || digest.to_string() != raw {
        return Err("canonical nonzero digest required".into());
    }
    Ok(digest)
}

pub fn evaluate(raw: &[u8]) -> Result<Value, Box<dyn Error>> {
    let request: Request = serde_json::from_slice(raw)?;
    if request.profile != REQUEST_PROFILE
        || request.queries.is_empty()
        || request.queries.len() > MAX_QUERIES
    {
        return Err("snapshot request profile or row bound differs".into());
    }
    for digest in [
        &request.feature_schema_digest,
        &request.normalization_digest,
        &request.target_units_digest,
    ] {
        canonical_nonzero_digest(digest)?;
    }
    let snapshot = &request.head;
    let cell_id = StableId::new(snapshot.cell_id.clone())?;
    let generation = Generation::new(snapshot.generation)?;
    let encoder_digest = canonical_nonzero_digest(&snapshot.encoder_digest)?;
    let head_digest = canonical_nonzero_digest(&snapshot.head_digest)?;
    if snapshot.action_ids.len() != snapshot.action_width {
        return Err("action labels must match native head geometry".into());
    }
    let mut actions = BTreeSet::new();
    for label in &snapshot.action_ids {
        StableId::new(label.clone())?;
        if !actions.insert(label) {
            return Err("duplicate action label".into());
        }
    }
    let head = CellHeadV1::new(
        cell_id.clone(),
        generation,
        encoder_digest,
        head_digest,
        snapshot.input_width,
        snapshot.action_width,
        snapshot.weights_q24.clone(),
        snapshot.bias_q24.clone(),
        snapshot.abstain_threshold_q24,
    )?;
    let driver = SuppliedFeatures { invocations: 0 };
    let mut owner = SharedEncoderOwnerV1::new(encoder_digest, generation, driver)?;
    let mut task_ids = BTreeSet::new();
    let mut outputs = Vec::with_capacity(request.queries.len());
    let mut head_evaluations = 0_u64;
    let started = Instant::now();
    for query in &request.queries {
        let request_id = StableId::new(query.task_id.clone())?;
        if !task_ids.insert(&query.task_id) {
            return Err("duplicate snapshot task id".into());
        }
        let feature_digest = canonical_nonzero_digest(&query.feature_digest)?;
        if feature_digest != canonical_shared_encoder_feature_digest_v1(&query.features_q24)
            || query.features_q24.len() != head.input_width()
        {
            return Err("snapshot feature digest or width differs".into());
        }
        let encoder_request = SharedEncoderRequestV1 {
            request_id,
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&query.features_q24),
            input_features_q24: query.features_q24.clone(),
        };
        let batch = owner.encode_for_cells(&encoder_request, std::slice::from_ref(&cell_id))?;
        let result = head.evaluate(&batch)?;
        head_evaluations = head_evaluations
            .checked_add(1)
            .ok_or("snapshot head evaluation counter overflow")?;
        outputs.push(json!({
            "task_id": query.task_id,
            "input_digest": batch.input_digest().to_string(),
            "feature_digest": batch.feature_digest().to_string(),
            "action_digest": result.action_digest.to_string(),
            "action_logits_q24": result.action_logits_q24.as_ref(),
            "value_q24": result.value_q24,
            "uncertainty_q24": result.uncertainty_q24,
            "abstain": result.abstain,
        }));
    }
    let elapsed = u64::try_from(started.elapsed().as_nanos())?;
    Ok(json!({
        "profile": OUTPUT_PROFILE,
        "request_digest": Digest32::of_bytes(raw).to_string(),
        "feature_driver": "supplied_q24_features",
        "feature_schema_digest": request.feature_schema_digest,
        "normalization_digest": request.normalization_digest,
        "target_units_digest": request.target_units_digest,
        "cell_id": snapshot.cell_id,
        "generation": snapshot.generation,
        "encoder_digest": snapshot.encoder_digest,
        "head_digest": snapshot.head_digest,
        "input_width": snapshot.input_width,
        "action_width": snapshot.action_width,
        "action_ids": snapshot.action_ids,
        "encoder_invocations": owner.into_driver().invocations,
        "head_evaluations": head_evaluations,
        "evaluation_elapsed_nanos": elapsed,
        "queries": outputs,
    }))
}
