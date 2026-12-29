//! A single in-flight development request over two inherited pipes. The
//! qualification driver stays private to tests. This accepts no user text,
//! changes no product profile and has no authority or retry protocol.
use super::gated_cpu::GatedHeadCandidateV2;
use super::gated_cpu::GatedHeadCpuDriverV2;
use super::*;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::AuthorityPosture;
use serde::Deserialize;
use serde_json::json;
use std::io::Read;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Handoff {
    request_id: String,
    request_digest: String,
    input_digest: String,
    feature: [i64; 2],
    model: String,
    manifest: String,
    encoder: String,
    head: String,
    catalog: String,
    width: usize,
    principal: String,
    semantic: String,
    reservation: String,
    quota: u64,
    tokens: u32,
    deadline: u64,
    valid_until: u64,
    epoch: u64,
    worker: String,
    generation: u64,
}

fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

#[test]
#[ignore = "requires an active local Cell host and the opt-in qualification relay"]
fn observe_one_live_cell_head() -> Result<(), Box<dyn StdError>> {
    assert_eq!(
        std::env::var("HEPTA_TEST_INFLIGHT_CELL_V1")?,
        "one-live-request"
    );
    let mut bytes = Vec::new();
    std::io::stdin().take(4097).read_to_end(&mut bytes)?;
    assert!(bytes.len() <= 4096);
    let live: Handoff = serde_json::from_slice(&bytes)?;
    assert_eq!(live.principal, digest("principal").to_string());
    assert_eq!(live.worker, "local-cell-development-v2");
    assert_eq!(live.reservation, "local-development-only");
    assert_eq!(
        (live.deadline, live.valid_until, live.epoch, live.generation),
        (5, 5, 1, 2)
    );
    assert_eq!((live.quota, live.tokens, live.width), (1, 1, 2));
    assert_eq!(live.model, "qualification.trace.cpu");
    assert_eq!(live.encoder, digest("trace-v2-input").to_string());
    const Q: i64 = 1 << 24;
    let head = GatedHeadCandidateV2 {
        cell_identity: "trace".to_owned(),
        encoder_digest: live.encoder.clone(),
        input_width: 2,
        output_width: 2,
        gate_q24: vec![Q, Q],
        drive_weights_q24: vec![Q / 2, Q / 4, 0, Q / 2],
        prediction_weights_q24: vec![0, 0, Q / 4, 0],
        drive_bias_q24: vec![0; 2],
        prediction_bias_q24: vec![0; 2],
    };
    let catalog = GatedHeadCpuDriverV2::catalog_digest_for(std::slice::from_ref(&head))?;
    assert_eq!(catalog, live.catalog);
    let manifest = ModelManifest {
        model_id: live.model.clone(),
        model_digest: digest(&format!("qualification.trace.cpu/{catalog}")).to_string(),
        weights_digest: catalog,
        tokenizer_digest: digest("qualification.no-tokenizer").to_string(),
        preprocessor_digest: digest("trace-v2-input").to_string(),
        quantization_digest: digest("qualification.q24").to_string(),
        runtime_digest: digest("qualification.gated-v2").to_string(),
        device_digest: digest("qualification.cpu").to_string(),
        maximum_tokens: live.tokens,
    };
    assert_eq!(manifest.model_digest, live.manifest);
    let mut driver = GatedHeadCpuDriverV2::new(manifest.clone())?;
    assert_eq!(driver.register_head(head)?, live.head);
    let control = NeuronFeatureRequestV1 {
        request_id: StableId::new(live.request_id.clone()).map_err(|_| "request")?,
        generation: Generation::new(live.generation).map_err(|_| "generation")?,
        model_id: StableId::new(live.model.clone()).map_err(|_| "model")?,
        encoder_digest: parse_digest32(&live.encoder)?,
        head_digest: parse_digest32(&live.head)?,
        weights_digest: parse_digest32(&live.catalog)?,
        input_digest: parse_digest32(&live.input_digest)?,
        feature_vector_q24: live.feature.to_vec(),
        expected_output_width: live.width,
    };
    assert_eq!(
        neuron_feature_request_digest_v1(&control)?.to_string(),
        live.request_digest
    );
    // Worker payload and typed control identity have different encodings.
    // Build only the local synthetic grant used by this qualification process.
    let grant = ResourceGrant {
        grant_id: "qualification.local".to_owned(),
        authority_epoch: live.epoch,
        generation: live.generation,
        expires_at_ms: live.valid_until,
        revoked: false,
        maximum_models: 1,
        maximum_active_requests: 1,
        maximum_memory_bytes: 16384,
        semantic_digest: live.semantic,
    };
    let mut physical = NeuronFeatureRequest {
        authorization: WorkerRequest {
            request_id: live.request_id,
            reservation_id: live.reservation,
            model_digest: live.manifest.clone(),
            payload_digest: String::new(),
            maximum_tokens: live.tokens,
            deadline_ms: live.deadline,
            lease_payload_digest: String::new(),
            reservation_model_digest: live.manifest,
            reservation_maximum_tokens: live.tokens,
            cancelled: false,
        },
        encoder_digest: live.encoder,
        head_digest: live.head,
        weights_digest: live.catalog,
        input_digest: live.input_digest,
        feature_vector_q24: live.feature.to_vec(),
        expected_output_width: live.width,
    };
    let payload = canonical_neuron_feature_payload_digest(&physical);
    physical.authorization.payload_digest = payload.clone();
    physical.authorization.lease_payload_digest = payload.clone();
    let mut owner = InferenceWorker::new(3, live.worker, live.generation, grant, driver)?;
    let loaded = owner.load_model(3, manifest)?;
    assert!(loaded.terminal_observed);
    let r = owner.run_neuron_features_receipt(4, &live.model, physical)?;
    assert_eq!(r.request_digest.to_string(), live.request_digest);
    assert_eq!(r.status, NeuronFeatureTerminalStatusV1::Succeeded);
    assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(r.observed_memory_bytes, loaded.observed_memory_bytes);
    assert!(owner.unload_model(4, &live.model)?.terminal_observed);
    let reply = json!({
        "request":r.request_digest.to_string(),
        "payload":payload,
        "runtime":r.runtime_tuple_digest.to_string(),
        "output":r.output_digest.to_string(),
        "receipt":r.receipt_digest.to_string(),
        "drive":r.drive_q24,
        "prediction":r.prediction_q24,
        "measurements":[r.observed_memory_bytes,r.transient_allocation_bytes,r.queue_age_micros,r.latency_micros],
        "succeeded":true,
        "authority":r.authority.grants_any(),
    });
    println!("WORKER269 {reply}");
    Ok(())
}
