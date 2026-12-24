//! A batch has one actual decoded head and sixteen original Reader calls.
use super::contract::Invocation;
use super::contract::PAIRS;
use super::contract::Q;
use super::contract::SharedProfile;
use super::features;
use super::head::Head;
use super::ledger::Ledger;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_infer_worker_host::model_worker::SequenceReadFenceV3;
use codex_hepta_infer_worker_host::model_worker::evaluate_sequence_heads_v3;
use serde_json::Value;
use serde_json::json;
use std::sync::Arc;

pub fn run(
    input: &Invocation,
    profile: &SharedProfile,
    head: &Head,
    ledger: &mut Ledger,
) -> Result<Value> {
    ensure!(input.windows.len() == 16, "one frozen training batch");
    let mut scores = Vec::with_capacity(16);
    for row in &input.windows {
        let sequence = features::build(input, profile, row, ledger.clock().expiry_ms())?;
        let sample = ledger.clock().sample()?;
        let fence = SequenceReadFenceV3 {
            now_ms: sample.unix_ms,
            expected_identity: sequence.identity().clone(),
            expected_content_digest: sequence.content_digest(),
            maximum_attention_pairs: PAIRS,
        };
        let index = ledger.begin(json!({
            "mode":"original_json_decoder_and_reader_only",
            "window_id":row.window_id,"input_binding":row.binding()?.to_string(),
            "head":head.identity,"feature_identity":sequence.identity().digest()?.to_string(),
            "feature_content":sequence.content_digest().to_string(),
            "actual_coordinates":sequence.coordinates().iter().map(|point| json!({
                "x":point.x,"y":point.y,"time_micros":point.time_micros,
            })).collect::<Vec<_>>(),
            "attention_pair_cap":PAIRS,
            "source_expiry_ms":sequence.expires_at_ms(),
        }))?;
        let started = std::time::Instant::now();
        let observed =
            evaluate_sequence_heads_v3(&fence, &sequence, &[Arc::clone(head.loaded.head())])?;
        let numerical_wall_ns = started.elapsed().as_nanos();
        ensure!(
            observed.cells.len() == 1 && observed.attention_pairs == PAIRS,
            "one actual complete Reader result"
        );
        let cell = &observed.cells[0];
        ensure!(
            cell.head_digest.to_string() == head.identity.sequence_head_digest
                && cell.cell_id.as_str() == profile.logical_cell_id.as_str()
                && cell.attention_pairs == PAIRS
                && (0..=Q).contains(&cell.score_q24),
            "actual Reader result binding"
        );
        let result = json!({
            "status":"COMPLETE","window_id":row.window_id,
            "score_q24":cell.score_q24,"attention_pairs":observed.attention_pairs,
            "head":head.identity,"feature_identity":observed.feature_identity_digest.to_string(),
            "feature_content":observed.feature_content_digest.to_string(),
            "observation_digest":observed.observation_digest.to_string(),
            "feature_payload_bytes":observed.feature_payload_bytes,
            "numeric_forward_wall_ns":numerical_wall_ns,
            "owner_current_and_cell_commit":null,
            "authority":"DENY_ALL",
        });
        scores.push(cell.score_q24);
        ledger.complete(index, result, 1)?;
    }
    Ok(
        json!({"scores_q24":scores,"actual_reader_calls":16,"attention_pairs":16*PAIRS,
        "scope":"ordinary numerical Reader; no parameter adoption or Cell commit"}),
    )
}
