//! A1 artificial-input numeric entry. Calls the original public CPU Reader.
//! This executable does not load R1/CURRENT, grant authority or run an Encoder.
use std::collections::BTreeSet;
use std::error::Error;
use std::io::{self, Read};
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_infer_core::sequence_feature_v3::{
    FeatureCoordinatesV3, FeatureModalityV3, FeatureSequenceIdentityV3,
    ImmutableFeatureSequenceV3,
};
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::model_worker::{
    SequenceAttentionPolicyV3, SequenceCellHeadV3, SequenceHeadBindingV3,
    SequenceHeadParametersV3, SequenceReadFenceV3, evaluate_sequence_heads_v3,
};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::{Deserialize, Serialize};
use serde_json::json;

const Q: i64 = 1 << 24;
const N: usize = 16;
const D: usize = 12;

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Case {
    id: String,
    x: Vec<Vec<i64>>,
    query: Vec<i64>,
    key: Vec<i64>,
    theta: Vec<i64>,
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut raw = Vec::new();
    io::stdin().take(1_048_577).read_to_end(&mut raw)?;
    if raw.len() > 1_048_576 {
        return Err("A1 input exceeds 1 MiB".into());
    }
    let cases: Vec<Case> = serde_json::from_slice(&raw)?;
    if cases.is_empty() || cases.len() > 64 {
        return Err("A1 requires 1..64 artificial cases".into());
    }
    let mut names = BTreeSet::new();
    let mut output = Vec::with_capacity(cases.len());
    for case in cases {
        if case.id.is_empty()
            || case.id.len() > 128
            || !case.id.is_ascii()
            || !names.insert(case.id.clone())
            || case.x.len() != N
            || case.x.iter().any(|row| row.len() != D)
            || case.x.iter().flatten().any(|x| !(-(Q / 48)..=Q / 48).contains(x))
            || case.query.len() != D
            || case.key.len() != D
            || case.theta.len() != 25
        {
            return Err("A1 fixed input domain".into());
        }
        if case.query.iter().chain(&case.key).chain(&case.theta[..24])
            .any(|value| !(-Q..=Q).contains(value))
            || !(Q / 4..=3 * Q / 4).contains(&case.theta[24])
        {
            return Err("A1 fixed parameter domain".into());
        }
        let case_bytes = serde_json::to_vec(&case)?;
        let input_digest = Digest32::of_bytes(&case_bytes);
        let generation = 1;
        let identity = FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: StableId::new("principal:learn-a1-artificial")?,
                purpose_id: StableId::new("purpose:numeric-qualification")?,
                scope_id: StableId::new("scope:learn-a1-fixed16x12")?,
                generation: Generation::new(generation)?,
                authority_epoch: 1,
                encoder_digest: Digest32::of_bytes(b"A1-artificial-no-encoder"),
                tokenizer_digest: Digest32::of_bytes(b"A1-no-tokenizer"),
                preprocessor_digest: Digest32::of_bytes(b"A1-hand-specified-tensor"),
                normalizer_digest: Digest32::of_bytes(b"A1-no-fitted-normalizer"),
                quantization_digest: Digest32::of_bytes(b"A1-Q24-nearest-even"),
                source_frontier_digest: Digest32::of_bytes(b"A1-artificial-source"),
                input_digest,
            },
            modality: FeatureModalityV3::Multimodal,
            preprocessing_digest: Digest32::of_bytes(b"A1-fixed16x12"),
            adapter_digest: Digest32::of_bytes(b"A1-fixed-time160000-causal"),
        };

        let expires_at_ms = 1000;
        let rows: Vec<i64> = case.x.iter().flatten().copied().collect();
        let coordinates: Vec<_> = (0..N).map(|row| FeatureCoordinatesV3 {
            x: 0, y: 0, time_micros: (row as u64) * 160_000,
        }).collect();
        let snapshot = Arc::new(ImmutableFeatureSequenceV3::build(
            identity.clone(), expires_at_ms, N, D,
            Arc::from(rows), Arc::from(vec![1_u8; N]), Arc::from(coordinates),
        )?);
        let head = Arc::new(SequenceCellHeadV3::new(
            SequenceHeadBindingV3 {
                cell_id: StableId::new("cell:learn-a1-head")?,
                encoder_digest: identity.base.encoder_digest,
                tokenizer_digest: identity.base.tokenizer_digest,
                normalizer_digest: identity.base.normalizer_digest,
                quantization_digest: identity.base.quantization_digest,
                preprocessing_digest: identity.preprocessing_digest,
                adapter_digest: identity.adapter_digest,
                modality: identity.modality,
                attention: SequenceAttentionPolicyV3::Causal,
            },
            SequenceHeadParametersV3 {
                query_q24: case.query.clone(),
                key_q24: case.key.clone(),
                value_q24: case.theta[..12].to_vec(),
                local_q24: case.theta[12..24].to_vec(),
                bias_q24: case.theta[24],
            },
        )?);
        let fence = SequenceReadFenceV3 {
            now_ms: 10,
            expected_identity: identity,
            expected_content_digest: snapshot.content_digest(),
            maximum_attention_pairs: 136,
        };
        let started = Instant::now();
        let observed = evaluate_sequence_heads_v3(&fence, &snapshot, &[Arc::clone(&head)])?;
        let elapsed_ns = u64::try_from(started.elapsed().as_nanos())?;
        if observed.cells.len() != 1
            || observed.attention_pairs != 136
            || observed.authority != AuthorityPosture::DENY_ALL
            || head.parameter_count() != 49
            || snapshot.values_q24() != case.x.iter().flatten().copied().collect::<Vec<_>>()
        {
            return Err("A1 ordinary Reader observation contract".into());
        }
        output.push(json!({
            "id": case.id,
            "score_q24": observed.cells[0].score_q24,
            "head_parameter_count": head.parameter_count(),
            "plastic_parameter_count": 25,
            "attention_pairs": observed.attention_pairs,
            "feature_payload_bytes": observed.feature_payload_bytes,
            "input_digest": hex(input_digest),
            "head_digest": hex(observed.cells[0].head_digest),
            "feature_digest": hex(observed.feature_content_digest),
            "observation_digest": hex(observed.observation_digest),
            "authority": "DENY_ALL",
            "numeric_forward_elapsed_ns": elapsed_ns,
        }));
    }
    println!("{}", serde_json::to_string(&json!({
        "schema": "hepta.learn.a1.reader-numeric.v1",
        "request_sha256": hex(Digest32::of_bytes(&raw)),
        "reader_calls": output.len(),
        "records": output,
        "r1_current_loaded": false,
        "production_owner_commits": 0,
    }))?);
    Ok(())
}

fn hex(digest: Digest32) -> String {
    digest.as_array().iter().map(|byte| format!("{byte:02x}")).collect()
}
