//! Ordinary source-only fixture: real local signature/nonce/WAL operations.
//! The fixed clock and supplied observation are qualification inputs. This
//! fixture makes no protected-clock, physical-model or production-trust claim.

use std::collections::BTreeSet;
use std::sync::Arc;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureBindingV1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureOwnerContextV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

struct FixtureClock;

impl AuthorityClock for FixtureClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(1_000)
    }
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}
fn id(value: &str) -> FixtureResult<StableId> {
    Ok(StableId::new(value)?)
}

#[test]
fn signed_neuron_intent_and_complete_receipt_reopen_without_new_claim() -> FixtureResult<()> {
    let root = tempfile::tempdir().expect("private fixture root");
    let journal_path = root.path().join("control.wal");
    let authority_path = root.path().join("authority");
    let request = NeuronFeatureRequestV1 {
        request_id: id("feature.request.1")?,
        generation: Generation::new(/*value*/ 2).expect("logical generation"),
        model_id: id("feature.model")?,
        encoder_digest: digest(b"encoder"),
        head_digest: digest(b"head"),
        weights_digest: digest(b"weights"),
        input_digest: digest(b"complete feature input"),
        feature_vector_q24: vec![1 << 24, 2 << 24],
        expected_output_width: 2,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: digest(b"manifest"),
        weights_digest: request.weights_digest,
        tokenizer_digest: digest(b"tokenizer"),
        preprocessor_digest: digest(b"preprocessor"),
        quantization_digest: digest(b"quantization"),
        runtime_digest: digest(b"runtime"),
        device_digest: digest(b"device"),
    };
    let binding = NeuronFeatureBindingV1::new(
        &request,
        &runtime,
        NeuronFeatureOwnerContextV1 {
            reservation_id: "feature.reservation.1".into(),
            principal_id: "feature.principal".into(),
            owner_revision: 4,
            worker_id: "feature.worker".into(),
            worker_generation: 9,
            scope_digest: digest(b"owner scope").to_string(),
            ndu_snapshot_digest: digest(b"exact NDU snapshot").to_string(),
            authority_epoch: 7,
            maximum_tokens: 8,
            quota_units: 10,
            deadline_ms: 2_000,
            reservation_valid_until_ms: 2_500,
        },
    )
    .expect("complete binding");
    let mut owner = DurableInferenceControl::open(&journal_path, /*capacity*/ 8).expect("owner");
    let assigned = owner
        .reserve_neuron_feature(/*now_ms*/ 1_000, binding.clone())
        .expect("durable assignment");
    assert_eq!(assigned.binding(), &binding);
    let plan = NeuronFeatureIntentPlanV1::from_owner(&owner, request.request_id.as_str())
        .expect("actual owner plan");
    let signer = SigningKey::from_bytes(&[47; 32]);
    let authority = FinalUseAuthority::open_state_dir_with_clock(
        &authority_path,
        "feature.fixture.issuer".into(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        Arc::new(FixtureClock),
    )
    .expect("qualification authority");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "feature.fixture.issuer".into(),
        authority_epoch: 7,
        grant_id: "feature.fixture.grant.1".into(),
        nonce: [19; 32],
        binding: plan.final_use_binding().clone(),
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 1_500,
    };
    let signature = signer
        .sign(&grant.signing_bytes().expect("signing bytes"))
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseGrant { grant, signature };
    let token = authority
        .claim(&signed, plan.final_use_binding())
        .expect("one actual nonce claim");
    let intent = prepare_neuron_feature_intent(&mut owner, &authority, &plan, token)
        .expect("fenced durable intent");
    assert_eq!(intent.record().state(), NeuronFeatureStateV1::Dispatching);
    assert_eq!(
        intent.witness().boundary,
        VerifiedUseBoundaryV1::DispatchEntry
    );
    let receipt = build_neuron_feature_receipt_v1(
        &request,
        runtime,
        NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: vec![1 << 24, 0],
            prediction_q24: vec![0, 1 << 24],
            observed_memory_bytes: 128,
            transient_allocation_bytes: 32,
            queue_age_micros: 1,
            latency_micros: 2,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        },
    )
    .expect("supplied normal observation");
    let terminal = owner
        .finish_neuron_feature(
            request.request_id.as_str(),
            intent.record().revision(),
            &request,
            &receipt,
            /*observed_tokens*/ Some(3),
            /*observed_usage_units*/ Some(2),
        )
        .expect("complete terminal record");
    assert_eq!(
        terminal.terminal_receipt().expect("complete receipt"),
        Some(receipt.clone())
    );
    assert_eq!(terminal.observed_tokens(), Some(3));
    assert_eq!(terminal.observed_usage_units(), Some(2));
    let bytes = std::fs::read(&journal_path).expect("actual journal bytes");
    let retry = owner
        .finish_neuron_feature(
            request.request_id.as_str(),
            terminal.revision(),
            &request,
            &receipt,
            /*observed_tokens*/ Some(3),
            /*observed_usage_units*/ Some(2),
        )
        .expect("exact retained terminal retry");
    assert_eq!(retry, terminal);
    assert_eq!(std::fs::read(&journal_path).expect("retry bytes"), bytes);
    drop(owner);
    let mut reopened =
        DurableInferenceControl::open(&journal_path, /*capacity*/ 8).expect("actual file reopen");
    assert_eq!(
        reopened
            .neuron_feature_record(request.request_id.as_str())
            .expect("read retained"),
        Some(&terminal),
    );
    assert_eq!(
        reopened
            .reserve_neuron_feature(/*now_ms*/ 9_000, binding)
            .expect("expired exact history lookup, no renewed authority"),
        terminal,
    );
    assert_eq!(std::fs::read(&journal_path).expect("reopen bytes"), bytes);
    assert_eq!(
        authority
            .capacity()
            .expect("retained nonce count")
            .used_nonces,
        1
    );
    Ok(())
}
