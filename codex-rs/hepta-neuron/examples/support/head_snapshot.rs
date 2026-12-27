//! Qualification-only evaluation of one supplied immutable native Cell head.
//! The feature driver passes frozen Q24 features through; it is not a learned encoder.
use std::collections::BTreeSet;
use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const MAX_REQUEST_BYTES: u64 = 16_777_216;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Snapshot {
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
    head: Snapshot,
    queries: Vec<Query>,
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

/// Read a caller-owned regular file. This is not a lock against concurrent writers;
/// collectors must freeze and independently retain their original request bytes.
pub fn run_file(path: &Path) -> Result<Value> {
    if !std::fs::symlink_metadata(path)?.file_type().is_file() {
        return Err("request path must be a regular file, not a symlink".into());
    }
    let file = File::open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > MAX_REQUEST_BYTES {
        return Err("request file must be regular and at most 16 MiB".into());
    }
    run(file)
}

/// Evaluate the supplied head once per query. No training or fitting occurs.
pub fn run(input: impl Read) -> Result<Value> {
    let mut bytes = Vec::new();
    input.take(MAX_REQUEST_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_REQUEST_BYTES {
        return Err("request exceeds 16 MiB".into());
    }
    let request: Request = serde_json::from_slice(&bytes)?;
    if request.profile != "hepta.cell-head.snapshot-evaluation.request.v1" {
        return Err("unsupported request profile".into());
    }
    if !(1..=4096).contains(&request.queries.len()) {
        return Err("expected 1..4096 queries".into());
    }
    for value in [
        &request.feature_schema_digest,
        &request.normalization_digest,
        &request.target_units_digest,
    ] {
        if value.parse::<Digest32>()?.is_zero() {
            return Err("semantic digests must be nonzero".into());
        }
    }
    let action_ids = request
        .head
        .action_ids
        .iter()
        .map(StableId::new)
        .collect::<std::result::Result<Vec<_>, _>>()?;
    if action_ids.len() != request.head.action_width
        || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
    {
        return Err("action IDs must be unique and match action_width".into());
    }
    let head = CellHeadV1::new(
        StableId::new(request.head.cell_id)?,
        Generation::new(request.head.generation)?,
        request.head.encoder_digest.parse()?,
        request.head.head_digest.parse()?,
        request.head.input_width,
        request.head.action_width,
        request.head.weights_q24,
        request.head.bias_q24,
        request.head.abstain_threshold_q24,
    )?;
    let mut task_ids = BTreeSet::new();
    let queries = request
        .queries
        .into_iter()
        .map(|query| {
            let task_id = StableId::new(query.task_id)?;
            if !task_ids.insert(task_id.clone()) {
                return Err("duplicate query task_id".into());
            }
            if query.features_q24.len() != head.input_width()
                || query
                    .features_q24
                    .iter()
                    .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
            {
                return Err("query feature width or range mismatch".into());
            }
            if query.feature_digest.parse::<Digest32>()?
                != canonical_shared_encoder_feature_digest_v1(&query.features_q24)
            {
                return Err("query feature_digest mismatch".into());
            }
            Ok(SharedEncoderRequestV1 {
                request_id: task_id,
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&query.features_q24),
                input_features_q24: query.features_q24,
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let mut encoder = SharedEncoderOwnerV1::new(
        head.encoder_digest(),
        head.generation(),
        SuppliedFeatures::default(),
    )?;
    let cell_ids = [head.cell_id().clone()];
    let mut outputs = Vec::with_capacity(queries.len());
    let mut head_evaluations = 0_usize;
    let start = Instant::now();
    for query in queries {
        let batch = encoder.encode_for_cells(&query, &cell_ids)?;
        let output = head.evaluate(&batch)?;
        head_evaluations += 1;
        outputs.push(serde_json::json!({
            "task_id": batch.request_id().as_str(),
            "input_digest": batch.input_digest().to_string(),
            "feature_digest": batch.feature_digest().to_string(),
            "action_digest": output.action_digest.to_string(),
            "action_logits_q24": output.action_logits_q24.as_ref(),
            "value_q24": output.value_q24,
            "uncertainty_q24": output.uncertainty_q24,
            "abstain": output.abstain,
        }));
    }
    let evaluation_elapsed_nanos = start.elapsed().as_nanos();
    Ok(serde_json::json!({
        "profile": "hepta.cell-head.snapshot-evaluation.v1",
        "request_digest": Digest32::of_bytes(&bytes).to_string(),
        "cell_id": head.cell_id().as_str(),
        "generation": head.generation().get(),
        "encoder_digest": head.encoder_digest().to_string(),
        "head_digest": head.head_digest().to_string(),
        "input_width": head.input_width(),
        "action_width": head.action_width(),
        "action_ids": action_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "feature_schema_digest": request.feature_schema_digest,
        "normalization_digest": request.normalization_digest,
        "target_units_digest": request.target_units_digest,
        "feature_driver": "supplied_q24_features",
        "encoder_invocations": encoder.into_driver().invocations,
        "head_evaluations": head_evaluations,
        "evaluation_elapsed_nanos": evaluation_elapsed_nanos,
        "queries": outputs,
    }))
}
