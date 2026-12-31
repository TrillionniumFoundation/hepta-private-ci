//! Invoke existing native consumer types. Auxiliary value/uncertainty rows are
//! explicit numeric qualification fixtures, never learned/calibrated policy.
use crate::EventStemDriver;
use crate::wire::Q24;
use crate::wire::Result;
use crate::wire::require;
use codex_hepta_infer_core::SharedStemQ24BufferV1;
use codex_hepta_infer_core::StemAccessContextV1;
use codex_hepta_infer_core::StemFeatureRefV1;
use codex_hepta_infer_core::StemHeadBindingV1;
use codex_hepta_infer_core::stem_encoder_pipeline_digest_v1;
use codex_hepta_infer_core::stem_feature_vector_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Serialize;

#[derive(Serialize)]
pub struct ConsumerResult {
    pub features_q24: Vec<i64>,
    pub echo_q24: Vec<i64>,
    pub negate_q24: Vec<i64>,
    pub shared_allocation: bool,
    pub encode_attempts: u64,
    pub projection_attempts: u64,
    pub cache_entries: usize,
    pub projection_digest: String,
    pub request_encoder_digest: String,
    pub complete_input_digest: String,
    pub feature_digest: String,
    pub borrowed_authority_deny_all: bool,
    pub rejected_wrong_head_generation: bool,
    pub rejected_revoked_access: bool,
    pub rejected_stale_lease: bool,
}

pub fn consume(driver: EventStemDriver, checkpoint: Digest32) -> Result<ConsumerResult> {
    let request = driver.request();
    let ids = [
        StableId::new("cell:echo").map_err(|e| e.to_string())?,
        StableId::new("cell:negate").map_err(|e| e.to_string())?,
    ];
    let mut owner = SharedEncoderOwnerV1::new(request.encoder_digest, request.generation, driver)
        .map_err(|error| error.to_string())?;
    let batch = owner
        .encode_for_cells(&request, &ids)
        .map_err(|error| error.to_string())?;
    let driver = owner.into_driver();
    let snapshot = driver.snapshot().ok_or("missing actual cache snapshot")?;
    let values = batch.feature_vector_q24();
    require(
        values.len() == 4 && values == snapshot.features_q24.as_ref(),
        "consumer feature shape",
    )?;
    let shared = batch
        .features_for_cell(&ids[0])
        .ok_or("missing echo")?
        .as_ptr()
        == batch
            .features_for_cell(&ids[1])
            .ok_or("missing negate")?
            .as_ptr();
    let mut outputs = Vec::new();
    let mut wrong_generation_rejected = true;
    for (index, id) in ids.iter().enumerate() {
        let mut weights = vec![0; 24];
        for row in 0..4 {
            weights[row * 4 + row] = if index == 0 { Q24 } else { -Q24 };
        }
        let bias = vec![0, 0, 0, 0, 0, Q24];
        let head_digest = canonical_cell_head_digest_v1(
            id,
            request.generation,
            request.encoder_digest,
            4,
            4,
            &weights,
            &bias,
            Q24,
        );
        let head = CellHeadV1::new(
            id.clone(),
            request.generation,
            request.encoder_digest,
            head_digest,
            4,
            4,
            weights,
            bias,
            Q24,
        )
        .map_err(|error| error.to_string())?;
        let output = head.evaluate(&batch).map_err(|error| error.to_string())?;
        require(
            output.value_q24 == 0 && output.uncertainty_q24 == Q24 && !output.abstain,
            "declared auxiliary rows",
        )?;
        outputs.push(output.action_logits_q24.to_vec());
        let wrong = codex_hepta_types::Generation::new(request.generation.get() + 1)
            .map_err(|e| e.to_string())?;
        let wrong_digest = canonical_cell_head_digest_v1(
            id,
            wrong,
            request.encoder_digest,
            4,
            4,
            head.weights_q24(),
            head.bias_q24(),
            Q24,
        );
        let wrong_head = CellHeadV1::new(
            id.clone(),
            wrong,
            request.encoder_digest,
            wrong_digest,
            4,
            4,
            head.weights_q24().to_vec(),
            head.bias_q24().to_vec(),
            Q24,
        )
        .map_err(|e| e.to_string())?;
        wrong_generation_rejected &= wrong_head.evaluate(&batch).is_err();
    }
    let identity = &snapshot.identity;
    let source = StemFeatureRefV1 {
        scope_id: identity.scope_id.clone(),
        principal_id: identity.principal_id.clone(),
        stem_model_id: StableId::new("hcsn-direct-event-ACT").map_err(|e| e.to_string())?,
        stem_generation: identity.generation,
        authority_epoch: identity.authority_epoch,
        lease_expires_at_ms: snapshot.expires_at_ms,
        stem_weights_digest: checkpoint,
        tokenizer_digest: identity.tokenizer_digest,
        preprocessor_digest: identity.preprocessor_digest,
        projection_digest: driver.projection_digest(),
        input_digest: identity.input_digest,
        feature_digest: stem_feature_vector_digest_v1(values).map_err(|e| e.to_string())?,
        feature_width: 4,
    };
    let head = StemHeadBindingV1 {
        request_id: request.request_id.clone(),
        head_model_id: ids[0].clone(),
        head_digest: Digest32::of_bytes(b"numeric-echo-consumer-v1"),
        head_weights_digest: Digest32::of_bytes(b"identity4-value0-uncertainty1-q24-v1"),
        required_stem_model_id: source.stem_model_id.clone(),
        required_stem_generation: source.stem_generation,
        required_encoder_digest: stem_encoder_pipeline_digest_v1(&source)
            .map_err(|e| e.to_string())?,
        required_tokenizer_digest: source.tokenizer_digest,
        required_preprocessor_digest: source.preprocessor_digest,
        required_projection_digest: source.projection_digest,
        required_feature_width: 4,
        expected_output_width: 4,
    };
    let mut access = StemAccessContextV1 {
        scope_id: source.scope_id.clone(),
        principal_id: source.principal_id.clone(),
        stem_generation: source.stem_generation,
        authority_epoch: source.authority_epoch,
        now_ms: 10,
        revocation_observed: false,
    };
    let buffer = SharedStemQ24BufferV1::from_unverified_source(source, values.to_vec())
        .map_err(|e| e.to_string())?;
    let view = buffer
        .borrow_for_head(&access, &head)
        .map_err(|e| e.to_string())?;
    require(
        view.feature_vector_q24() == values,
        "borrowed original request values",
    )?;
    let denied = view.authority() == AuthorityPosture::DENY_ALL;
    access.revocation_observed = true;
    let revoked = buffer.borrow_for_head(&access, &head).is_err();
    access.revocation_observed = false;
    access.now_ms = snapshot.expires_at_ms;
    let expired = buffer.borrow_for_head(&access, &head).is_err();
    Ok(ConsumerResult {
        features_q24: values.to_vec(),
        echo_q24: outputs.remove(0),
        negate_q24: outputs.remove(0),
        shared_allocation: shared,
        encode_attempts: driver.encode_attempts,
        projection_attempts: driver.projection_attempts,
        cache_entries: driver.cached_entries(),
        projection_digest: driver.projection_digest().to_string(),
        request_encoder_digest: request.encoder_digest.to_string(),
        complete_input_digest: identity.input_digest.to_string(),
        feature_digest: snapshot.content_digest.to_string(),
        borrowed_authority_deny_all: denied,
        rejected_wrong_head_generation: wrong_generation_rejected,
        rejected_revoked_access: revoked,
        rejected_stale_lease: expired,
    })
}
