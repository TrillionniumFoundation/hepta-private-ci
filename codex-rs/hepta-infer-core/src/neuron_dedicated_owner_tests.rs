//! Current shared-owner boundaries for the restored dedicated Neuron namespace.
use super::super::super::generation::GenerationBindingV1;
use super::super::super::native::NativePreparedInputV2;
use super::super::super::native::NativeRequest;
use super::super::super::neuron::NeuronFeatureBindingV1;
use super::super::super::neuron::NeuronFeatureDispatchEvidenceV1;
use super::super::super::neuron::NeuronFeatureNoEffectReasonV1;
use super::super::super::neuron::NeuronFeatureOwnerContextV1;
use super::super::super::neuron::NeuronFeatureRecordV1;
use super::super::super::neuron::NeuronFeatureStateV1;
use super::*;
use pretty_assertions::assert_eq;

fn binding(request: &NeuronFeatureRequestV1, reservation_id: &str) -> NeuronFeatureBindingV1 {
    checked(NeuronFeatureBindingV1::new(
        request,
        &runtime(),
        NeuronFeatureOwnerContextV1 {
            reservation_id: reservation_id.into(),
            principal_id: "principal".into(),
            owner_revision: 3,
            worker_id: "worker".into(),
            worker_generation: 1,
            scope_digest: d("scope").to_string(),
            ndu_snapshot_digest: d("ndu").to_string(),
            authority_epoch: 1,
            maximum_tokens: 1,
            quota_units: 1,
            deadline_ms: 100,
            reservation_valid_until_ms: 100,
        },
    ))
}

fn evidence(record: &NeuronFeatureRecordV1) -> NeuronFeatureDispatchEvidenceV1 {
    NeuronFeatureDispatchEvidenceV1 {
        intent_digest: checked(record.binding().intent_digest(record.revision())).to_string(),
        final_use_binding_sha256: d("final-use-binding").to_string(),
        signer_id: "signer".into(),
        grant_id: "grant".into(),
        authority_epoch: 1,
        claim_revocation_revision: 1,
        claim_revocation_head_sha256: d("revocation-head").to_string(),
        claim_witness_sha256: d("claim-witness").to_string(),
        entry_revocation_revision: 1,
        entry_witness_sha256: d("entry-witness").to_string(),
        verified_at_unix_ms: 10,
    }
}

#[test]
fn dedicated_live_abort_survives_whole_owner_prefix_but_cold_reopen_cannot_reuse_it() {
    let fixture = Fixture::new();
    let canonical = request("canonical-pending");
    let dedicated = request("dedicated-dispatch");
    let cold = request("dedicated-cold");
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(8192)));
    checked(assign(&mut control, &canonical));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, canonical.clone(), runtime()));
    let admitted = checked(control.reserve_neuron_feature(
        /*now_ms*/ 10,
        binding(&dedicated, "reservation:dedicated-dispatch"),
    ));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        (8 + 64 + 3 * 32) * 1024
    );
    let (dispatched, token) = checked(control.record_neuron_feature_dispatch_with_abort(
        dedicated.request_id.as_str(),
        admitted.revision(),
        evidence(&admitted),
    ));
    let canonical_before = checked(control.neuron_feature_record(&canonical)).cloned();
    let before = owned_journal_bytes(&mut control);
    let suffix = before
        .windows(JOURNAL_PREFIX.len())
        .position(|bytes| bytes == JOURNAL_PREFIX.as_bytes())
        .expect("dependent feature frame");
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    let compacted = checked(control.compact_journal());
    assert!(compacted.after_bytes < compacted.before_bytes);
    assert_eq!(compacted.reserved_headroom_bytes, reserved);
    assert!(owned_journal_bytes(&mut control).ends_with(&before[suffix..]));
    assert_eq!(
        checked(control.neuron_feature_record(&canonical)).cloned(),
        canonical_before
    );
    assert_eq!(
        checked(control.neuron_feature_record(dedicated.request_id.as_str())),
        Some(&dispatched)
    );
    let closed = checked(control.close_neuron_feature_before_effect(
        token,
        NeuronFeatureNoEffectReasonV1::CurrentOwnerChanged,
    ));
    assert_eq!(closed.state(), NeuronFeatureStateV1::ClosedBeforeEffect);
    assert_eq!(closed.observed_tokens(), None);
    assert_eq!(closed.observed_usage_units(), None);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        (8 + 64) * 1024
    );

    let admitted = checked(control.reserve_neuron_feature(
        /*now_ms*/ 10,
        binding(&cold, "reservation:dedicated-cold"),
    ));
    let (dispatched, cold_token) = checked(control.record_neuron_feature_dispatch_with_abort(
        cold.request_id.as_str(),
        admitted.revision(),
        evidence(&admitted),
    ));
    let before = owned_journal_bytes(&mut control);
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        reopened.close_neuron_feature_before_effect(
            cold_token,
            NeuronFeatureNoEffectReasonV1::DeadlineExpired,
        ),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(
        reopened.record_neuron_feature_dispatch(
            cold.request_id.as_str(),
            dispatched.revision(),
            evidence(&dispatched),
        ),
        Err(Error::InvalidTransition)
    );
    assert_eq!(owned_journal_bytes(&mut reopened), before);
    assert_eq!(
        checked(reopened.neuron_feature_record(cold.request_id.as_str())),
        Some(&dispatched)
    );
    assert_eq!(
        checked(reopened.neuron_feature_record(dedicated.request_id.as_str())),
        Some(&closed)
    );
    assert_eq!(
        checked(reopened.neuron_feature_record(&canonical)).cloned(),
        canonical_before
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        (8 + 64 + 2 * 32) * 1024
    );
}

#[test]
fn dedicated_request_and_reservation_tombstones_exclude_current_admission_families() {
    let fixture = Fixture::new();
    let req = request("shared-request-identity");
    let mut control = fixture.open();
    let admitted = checked(control.reserve_neuron_feature(
        /*now_ms*/ 10,
        binding(&req, "shared-reservation-identity"),
    ));
    let before = owned_journal_bytes(&mut control);
    assert_eq!(assign(&mut control, &req), Err(Error::Conflict));
    let input = NativePreparedInputV2 {
        schema_version: 2,
        prompt: "original prepared native input".into(),
        context_query: None,
        agentd_socket: fixture.0.with_extension("socket"),
        timeout_ms: 100,
        intelligence: None,
    };
    let native = NativeRequest {
        request_id: req.request_id.to_string(),
        principal_id: "principal".into(),
        worker_generation: 1,
        model: "model".into(),
        payload_digest: checked(input.payload_digest()),
    };
    assert_eq!(
        control.reserve_native(native.clone(), /*maximum_in_flight*/ 1),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.reserve_native_prepared_v2(
            native.clone(),
            /*maximum_in_flight*/ 1,
            input.clone()
        ),
        Err(Error::Conflict)
    );
    let payload = b"real generation payload";
    let generation = GenerationBindingV1 {
        request_id: req.request_id.to_string(),
        principal_id: "principal".into(),
        worker_generation: 1,
        manifest_digest: *d("manifest").as_array(),
        request_digest: *d("generation-request").as_array(),
        predecessor_digest: *d("predecessor").as_array(),
        payload_digest: *Digest32::of_bytes(payload).as_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: 1,
        deadline_micros: 100,
    };
    assert!(matches!(
        control.admit_generation(/*now_micros*/ 10, generation.clone(), payload),
        Err(Error::Conflict)
    ));
    assert_eq!(owned_journal_bytes(&mut control), before);
    let closed = checked(
        control.cancel_neuron_feature_before_dispatch(req.request_id.as_str(), admitted.revision()),
    );
    assert_eq!(
        closed.state(),
        NeuronFeatureStateV1::CancelledBeforeDispatch
    );
    assert_eq!(
        checked(control.reserve_neuron_feature(/*now_ms*/ 1000, admitted.binding().clone())),
        closed
    );
    let another = request("another-request");
    let submitted = checked(control.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: another.request_id.to_string(),
            principal_id: "principal".into(),
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(&another)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: d("another").to_string(),
        },
    ));
    let before = owned_journal_bytes(&mut control);
    assert_eq!(
        control.reserve(
            /*now_ms*/ 10,
            another.request_id.as_str(),
            submitted.revision,
            Reservation {
                reservation_id: "shared-reservation-identity".into(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: 1,
                valid_until_ms: 100,
            },
        ),
        Err(Error::Conflict)
    );
    assert_eq!(owned_journal_bytes(&mut control), before);
    drop(control);
    let reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(req.request_id.as_str())),
        Some(&closed)
    );
    drop(reopened);

    // Positive controls use the same actual prepared input and generation payload.
    // Their existing owners then prevent a dedicated owner from taking that ID.
    let native_fixture = Fixture::new();
    let mut native_owner = native_fixture.open();
    checked(native_owner.reserve_native_prepared_v2(native, /*maximum_in_flight*/ 1, input));
    let before = owned_journal_bytes(&mut native_owner);
    assert_eq!(
        native_owner
            .reserve_neuron_feature(/*now_ms*/ 10, binding(&req, "native-reservation")),
        Err(Error::Conflict)
    );
    assert_eq!(owned_journal_bytes(&mut native_owner), before);
    let generation_fixture = Fixture::new();
    let mut generation_owner = generation_fixture.open();
    let (_, token) =
        checked(generation_owner.admit_generation(/*now_micros*/ 10, generation, payload));
    assert!(token.is_some());
    let before = owned_journal_bytes(&mut generation_owner);
    assert_eq!(
        generation_owner
            .reserve_neuron_feature(/*now_ms*/ 10, binding(&req, "generation-reservation")),
        Err(Error::Conflict)
    );
    assert_eq!(owned_journal_bytes(&mut generation_owner), before);
}

#[test]
fn replay_rejects_cross_family_request_and_reservation_identity_in_both_history_orders() {
    for shared_request in [true, false] {
        let ordinary_fixture = Fixture::new();
        let dedicated_fixture = Fixture::new();
        let ordinary = request("ordinary-source");
        let dedicated = if shared_request {
            ordinary.clone()
        } else {
            request("dedicated-source")
        };
        let reservation = if shared_request {
            "dedicated-reservation".to_string()
        } else {
            format!("reservation:{}", ordinary.request_id)
        };
        let mut ordinary_owner = ordinary_fixture.open();
        checked(assign(&mut ordinary_owner, &ordinary));
        let ordinary_bytes = owned_journal_bytes(&mut ordinary_owner);
        drop(ordinary_owner);
        let mut dedicated_owner = dedicated_fixture.open();
        checked(
            dedicated_owner
                .reserve_neuron_feature(/*now_ms*/ 10, binding(&dedicated, &reservation)),
        );
        let dedicated_bytes = owned_journal_bytes(&mut dedicated_owner);
        drop(dedicated_owner);
        // Both original histories independently replay before testing their collision.
        drop(ordinary_fixture.open());
        drop(dedicated_fixture.open());
        for dedicated_first in [true, false] {
            let mut combined = Vec::new();
            if dedicated_first {
                combined.extend_from_slice(&dedicated_bytes);
                combined.extend_from_slice(&ordinary_bytes);
            } else {
                combined.extend_from_slice(&ordinary_bytes);
                combined.extend_from_slice(&dedicated_bytes);
            }
            checked(fs::write(&ordinary_fixture.0, &combined));
            let error = DurableInferenceControl::open(&ordinary_fixture.0, /*capacity*/ 2048)
                .expect_err("cross-family historical identity must not create another owner");
            assert_eq!(
                error,
                if shared_request && !dedicated_first {
                    Error::Conflict
                } else {
                    Error::CapacityExceeded
                }
            );
            assert_eq!(checked(fs::read(&ordinary_fixture.0)), combined);
        }
    }
}

#[test]
fn failed_dedicated_append_preserves_all_live_records_and_their_separate_reservations() {
    let fixture = Fixture::new();
    let canonical = request("canonical-before-write-failure");
    let dedicated = request("dedicated-before-write-failure");
    let mut control = fixture.open();
    checked(assign(&mut control, &canonical));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, canonical.clone(), runtime()));
    let retained = checked(control.reserve_neuron_feature(
        /*now_ms*/ 10,
        binding(&dedicated, "dedicated-before-write-failure-reservation"),
    ));
    let canonical_before = checked(control.neuron_feature_record(&canonical)).cloned();
    let before = owned_journal_bytes(&mut control);
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    control.file = checked(fs::File::open(&fixture.0));
    checked(control.file.try_lock());
    assert!(matches!(
        control.cancel_neuron_feature_before_dispatch(
            dedicated.request_id.as_str(),
            retained.revision()
        ),
        Err(Error::Io(_))
    ));
    assert!(control.poisoned);
    assert_eq!(
        control
            .neuron_dispatch
            .records
            .get(dedicated.request_id.as_str()),
        Some(&retained)
    );
    assert_eq!(
        control
            .neuron
            .records
            .get(canonical.request_id.as_str())
            .cloned(),
        canonical_before
    );
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(owned_journal_bytes(&mut control), before);
    assert_eq!(
        control.neuron_feature_record(dedicated.request_id.as_str()),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(
        control.neuron_feature_record(&canonical),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(dedicated.request_id.as_str())),
        Some(&retained)
    );
    assert_eq!(
        checked(reopened.neuron_feature_record(&canonical)).cloned(),
        canonical_before
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(owned_journal_bytes(&mut reopened), before);
}
