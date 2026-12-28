//! Compact projections accompany, rather than replace, all original journals.
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use serde_json::Value;
use serde_json::json;
pub fn checkpoint(value: &CellWitnessedCheckpointV1) -> Value {
    let r = &value.receipt;
    json!({
        "journal_header":value.journal_header_digest.to_string(),
        "shared_frame_anchor_debug":format!("{:?}",value.shared_frame_anchor),
        "partition_revision":value.partition_snapshot.revision,
        "definition_digest":value.partition_snapshot.definition_digest.to_string(),
        "writer_epoch":value.partition_snapshot.writer_epoch,
        "scope":{"agent":r.scope.agent_id.to_string(),"cell":r.scope.cell_id.to_string(),
            "run":r.scope.run_id.to_string(),"principal":r.scope.principal_digest.to_string()},
        "operation_id":r.operation_id.to_string(),"operation_digest":r.operation_digest.to_string(),
        "semantic_request_digest":r.semantic_request_digest.to_string(),
        "bundle_digest":r.bundle_digest.to_string(),"source_frontier":r.source_frontier.to_string(),
        "checkpoint_before":r.checkpoint_before.to_string(),"checkpoint_after":r.checkpoint_after.to_string(),
        "model_output_digest":r.model_output_digest.to_string(),
        "drive_q24":r.representation.drive_q24,"prediction_q24":r.representation.prediction_q24,
        "activation_q24":value.activation_q24(),
        "policy":r.policy.iter().map(|p|json!({"candidate":p.candidate_id.to_string(),
            "allowed":p.allowed,"probability_ppm":p.probability_ppm})).collect::<Vec<_>>(),
        "selected_candidate":r.selected_candidate.to_string(),"confidence_ppm":r.confidence_ppm,
        "ood_ppm":r.ood_ppm,"deadline_exceeded":r.deadline_exceeded,
        "cost":{"model_latency_micros":r.cost.model_latency_micros,
            "queue_age_micros":r.cost.queue_age_micros,"resident_bytes":r.cost.resident_bytes,
            "transient_allocation_bytes":r.cost.transient_allocation_bytes,"checkpoint_bytes":r.cost.checkpoint_bytes,
            "consumed_input_bytes":r.cost.consumed_input_bytes,"truncated_input_bytes":r.cost.truncated_input_bytes},
        "authority":"DENY_ALL"
    })
}
