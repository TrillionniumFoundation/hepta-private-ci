//! Synthetic, versioned native + MCP observations through real learning types.
//! No external requests, independent users, or authenticated teachers are claimed.

use std::collections::BTreeMap;

use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;
use serde_json::json;

use super::Echo;
use super::digest;
use super::id;
use crate::support::FixtureValue;

const Q: i64 = 1 << 24;

/// One native and one MCP batch, merged by HeadStatisticsV1::merge_exact.
/// The returned pins must accompany the candidate into owner publication.
pub(super) fn trajectory_candidate() -> (CellHeadRidgeCandidateV1, Vec<TrajectoryHeadBatchV1>) {
    let cell = id("cell:durable-ridge");
    let generation = Generation::new(7).fixture();
    let encoder = digest("fixture:encoder");
    let weights = vec![0; 4];
    let bias = vec![0, 0, Q / 8, Q / 4];
    let head_digest =
        canonical_cell_head_digest_v1(&cell, generation, encoder, 1, 2, &weights, &bias, Q / 2);
    let head = CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        1,
        2,
        weights,
        bias,
        Q / 2,
    )
    .fixture();
    let actions = vec![id("left"), id("right")];
    let prior = AnchoredHeadPriorV1::from_cell_head(&head, actions.clone(), Q).fixture();
    let contract = HeadLearningContractV1 {
        encoder_digest: encoder,
        feature_schema_digest: digest("fixture:feature"),
        normalization_digest: digest("fixture:normalization"),
        target_units_digest: trajectory_head_target_units_v1(),
        objective_digest: anchored_head_ridge_objective_v1(),
        prior_digest: prior.digest(),
        generation,
        feature_width: 1,
        action_ids: actions,
    };
    let native = observation_batch(&head, &contract, "native", -Q, "left", true);
    let mcp = observation_batch(&head, &contract, "mcp", Q, "right", false);
    let merged = native.statistics().merge_exact(mcp.statistics()).fixture();
    let declaration = CellHeadLearningDeclarationV1 {
        semantic_owner_record_digest: digest("fixture:semantic-owner-record"),
        source_head_digest: head.head_digest(),
        contract,
    };
    let candidate =
        propose_cell_head_ridge_v1(&head, &declaration, &merged, Q, 8 * Q as u64).fixture();
    (candidate, vec![native, mcp])
}

fn observation_batch(
    head: &CellHeadV1,
    contract: &HeadLearningContractV1,
    tag: &str,
    x: i64,
    label: &str,
    native: bool,
) -> TrajectoryHeadBatchV1 {
    let host_version = format!("fixture-host:{tag}:1");
    let source = TrajectorySourceV1 {
        namespace_digest: digest(&format!("fixture:capture-owner:{tag}")),
        schema_digest: digest(&format!("fixture:schema:{tag}")),
        host_version_digest: digest(&host_version),
        teacher_id: id(&format!("teacher:{tag}")),
        teacher_provider: id(&format!("provider:{tag}")),
        teacher_model: id(&format!("model:{tag}")),
        teacher_version_digest: digest(&format!("fixture:model-version:{tag}:1")),
        episode_id: id(&format!("episode:{tag}")),
        occurrence_id: id(&format!("occurrence:{tag}")),
    };
    let map = TrajectoryActionMapV1 {
        source_schema_digest: source.schema_digest,
        label_to_action: BTreeMap::from([
            ("left".to_owned(), id("left")),
            ("right".to_owned(), id("right")),
        ]),
    };
    let mut encoder =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), Echo).fixture();
    let features = encoder
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id(&format!("encoder-request:{tag}")),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&[x]),
                input_features_q24: vec![x],
            },
            std::slice::from_ref(head.cell_id()),
        )
        .fixture();
    let record: NativeRunRecord = serde_json::from_value(json!({
        "request": { "request_id": source.occurrence_id.as_str(), "principal_id": source.teacher_id.as_str(),
            "worker_generation": 7, "model": source.teacher_model.as_str(), "payload_digest": digest("payload").to_string() },
        "revision": 4, "state": "released",
        "dispatch": { "thread_id": source.episode_id.as_str(), "model_provider": source.teacher_provider.as_str(),
            "context_digest": digest("context").to_string(), "codex_payload_digest": digest("payload").to_string(),
            "codex_request_digest": digest("request").to_string(), "app_server_version": host_version,
            "protocol_id": "codex.app-server.v2", "codex_source_admission_digest": digest("admission").to_string(),
            "codex_home_digest": digest("home").to_string(), "codex_connection_id": 1,
            "codex_session_id": "fixture:session", "codex_deadline_ms": 1000,
            "codex_authority_epoch": 1, "codex_revocation_revision": 1,
            "codex_revocation_head_sha256": digest("revocation").to_string(),
            "codex_authority_witness_sha256": digest("fixture-witness").to_string() },
        "turn_id": "fixture:turn", "cancel_requested": false, "pre_dispatch_stop": null,
        "dispatch_rejection": null,
        "observation": { "thread_id": source.episode_id.as_str(), "turn_id": "fixture:turn",
            "model": source.teacher_model.as_str(), "model_provider": source.teacher_provider.as_str(),
            "status": "completed", "boundary_status": "succeeded", "output": label,
            "observed_output_tokens": null, "terminal_observed": true, "stop_reason": null,
            "owner_authority": { "state": "observed_ready" },
            "codex_terminal_correlation_digest": digest("terminal").to_string() }
    })).fixture();
    let request = json!({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": { "name": label, "arguments": {}, "_meta": {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": { "name": "fixture", "version": host_version },
            "io.modelcontextprotocol/clientCapabilities": {}
        } }
    })
    .to_string();
    let response = r#"{"jsonrpc":"2.0","id":1,"result":{"resultType":"complete","content":[{"type":"text","text":"fixture result"}],"isError":false}}"#;
    let source_record_digest = if native {
        native_capture_record_digest_v1(&record).fixture()
    } else {
        trajectory_mcp_exchange_digest_v1(&request, response).fixture()
    };
    let projection = TrajectoryProjectionV1 {
        source_record_digest,
        input_digest: features.input_digest(),
        feature_digest: features.feature_digest(),
        profile_digest: digest("fixture:projection"),
    };
    let observed = TrajectoryHeadObservationV1 {
        source: &source,
        action_map: &map,
        projection: &projection,
        contract,
        features: &features,
        cell_id: head.cell_id(),
    };
    let sample = if native {
        TrajectoryHeadSampleV1::from_native(&observed, &record).fixture()
    } else {
        TrajectoryHeadSampleV1::from_mcp(&observed, &request, response).fixture()
    };
    TrajectoryHeadBatchV1::from_samples(contract, &[sample]).fixture()
}
