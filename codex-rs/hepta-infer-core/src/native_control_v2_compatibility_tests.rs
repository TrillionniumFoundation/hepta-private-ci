//! Compatibility at the original journal cuts, exercised through the real owner.

use super::*;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

use crate::durable_control::capture::native_capture_record_digest_v1;
use crate::durable_control::capture::native_capture_request_v1;

// This is the pre-V2 physical-record wire shape. Field order is part of the
// bytes already bound by capture attempts and material completion digests.
#[derive(serde::Serialize)]
struct LegacyRecord<'a> {
    request: &'a NativeRequest,
    revision: u64,
    state: NativeReservationState,
    dispatch: &'a Option<NativeDispatch>,
    turn_id: &'a Option<String>,
    cancel_requested: bool,
    pre_dispatch_stop: &'a Option<String>,
    dispatch_rejection: &'a Option<NativeDispatchRejection>,
    observation: &'a Option<NativeRunOutput>,
}

fn legacy_record_bytes(record: &NativeRunRecord) -> Vec<u8> {
    serde_json::to_vec(&LegacyRecord {
        request: &record.request,
        revision: record.revision,
        state: record.state,
        dispatch: &record.dispatch,
        turn_id: &record.turn_id,
        cancel_requested: record.cancel_requested,
        pre_dispatch_stop: &record.pre_dispatch_stop,
        dispatch_rejection: &record.dispatch_rejection,
        observation: &record.observation,
    })
    .unwrap()
}

// Read the already-owned descriptor, including on Windows where opening the
// pathname again can conflict with the existing exclusive journal lock.
fn owned_bytes(file: &mut File) -> std::io::Result<Vec<u8>> {
    let original = file.stream_position()?;
    let read = (|| {
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        let mut bytes = Vec::new();
        (&mut *file)
            .take(crate::durable_control::MAX_JOURNAL_BYTES + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > crate::durable_control::MAX_JOURNAL_BYTES {
            return Err(std::io::Error::other("journal exceeds its original limit"));
        }
        Ok(bytes)
    })();
    let restored = file.seek(SeekFrom::Start(original));
    match (read, restored) {
        (_, Err(error)) | (Err(error), Ok(_)) => Err(error),
        (Ok(bytes), Ok(_)) => Ok(bytes),
    }
}

fn dispatch_with_material_binding(control: &mut DurableInferenceControl) -> String {
    let input = serde_json::json!({
        "threadId": "thread-1",
        "clientUserMessageId": "request-1",
        "input": [{"type": "text", "text": "the actual pre-terminal input"}],
    })
    .to_string();
    let mut bound = dispatch("thread-1");
    bound.codex_payload_digest = Some(Digest32::of_bytes(input.as_bytes()).to_string());
    bound.codex_request_digest = Some("c".repeat(64));
    bound.app_server_version = Some("fixture-version".to_string());
    bound.protocol_id = Some("codex.app-server.v2".to_string());
    bound.codex_source_admission_digest = Some("f".repeat(64));
    bound.codex_home_digest = Some("1".repeat(64));
    bound.codex_connection_id = Some(7);
    bound.codex_session_id = Some("session-1".to_string());
    bound.codex_deadline_ms = Some(NOW + 1_000);
    bound.codex_authority_epoch = Some(9);
    bound.codex_revocation_revision = Some(3);
    bound.codex_revocation_head_sha256 = Some("3".repeat(64));
    bound.codex_authority_witness_sha256 = Some("2".repeat(64));
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control.dispatch_native("request-1", bound).unwrap();
    input
}

#[test]
fn legacy_record_digest_and_mixed_historical_cuts_survive_cold_reopen() {
    let paths = TestPaths::new("legacy-mixed-record");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    let input = dispatch_with_material_binding(&mut control);
    control
        .begin_native_turn_material("request-1", input, /*teacher_profile_digest*/ None)
        .unwrap();
    control
        .native_started("request-1", "turn-1".to_string())
        .unwrap();
    let observed = terminal_output("thread-1", "turn-1", "the actual terminal answer");
    let physical = control
        .settle_native("request-1", observed.clone())
        .unwrap();
    let legacy = legacy_record_bytes(&physical);
    assert_eq!(serde_json::to_vec(&physical).unwrap(), legacy);
    assert_eq!(
        serde_json::from_slice::<NativeRunRecord>(&legacy).unwrap(),
        physical
    );
    let expected_digest =
        Digest32::of_parts(&[b"hepta.native-capture.physical-record.v1\0", &legacy]);
    assert_eq!(
        native_capture_record_digest_v1(&physical).unwrap(),
        expected_digest
    );
    let material = control
        .complete_native_turn_material("request-1", /*observed*/ None)
        .unwrap();
    assert_eq!(
        material.completion.as_ref().unwrap().native_record_digest,
        expected_digest
    );
    let capture_request = native_capture_request_v1(
        &physical,
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        r#"{"observation":"fixture"}"#.to_string(),
    )
    .unwrap();
    control
        .begin_native_capture(capture_request.clone())
        .unwrap();
    let capture = control
        .record_native_capture_response(
            "request-1",
            &capture_request.attempt_id,
            &capture_request.request_digest,
            r#"{"claim":"fixture-response"}"#.to_string(),
        )
        .unwrap();
    let journal = owned_bytes(&mut control.file).unwrap();
    for absent in [
        "execution_binding",
        "protected_output",
        "reconciliation",
        "retirement",
    ] {
        assert!(!String::from_utf8_lossy(&journal).contains(absent));
    }
    drop(control);

    let mut reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&physical));
    assert_eq!(
        reopened.native_capture_record("request-1").unwrap(),
        Some(&capture)
    );
    assert_eq!(
        reopened.native_turn_material("request-1").unwrap(),
        Some(&material)
    );
    assert_eq!(owned_bytes(&mut reopened.file).unwrap(), journal);
    let mut refined = observed;
    refined.observed_output_tokens = Some(8);
    let latest = reopened.settle_native("request-1", refined).unwrap();
    assert_ne!(
        native_capture_record_digest_v1(&latest).unwrap(),
        expected_digest
    );
    drop(reopened);

    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&latest));
    assert_eq!(
        reopened.native_turn_material("request-1").unwrap(),
        Some(&material)
    );
    // The capture API still refuses to reinterpret its older snapshot as the
    // later physical revision, while replay preserves the original event cut.
    assert_eq!(
        reopened.native_capture_record("request-1"),
        Err(Error::Conflict)
    );
}

#[test]
fn each_mixed_record_family_refuses_native_only_maintenance_before_io() {
    enum MixedRecord {
        Material,
        Capture,
    }
    for kind in [MixedRecord::Material, MixedRecord::Capture] {
        let label = match kind {
            MixedRecord::Material => "material-maintenance-refusal",
            MixedRecord::Capture => "capture-maintenance-refusal",
        };
        let paths = TestPaths::new(label);
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        let input = dispatch_with_material_binding(&mut control);
        match kind {
            MixedRecord::Material => {
                control
                    .begin_native_turn_material(
                        "request-1",
                        input,
                        /*teacher_profile_digest*/ None,
                    )
                    .unwrap();
            }
            MixedRecord::Capture => {
                control
                    .native_started("request-1", "turn-1".to_string())
                    .unwrap();
                let native = control
                    .settle_native("request-1", terminal_output("thread-1", "turn-1", "answer"))
                    .unwrap();
                let capture = native_capture_request_v1(
                    &native,
                    Digest32::of_bytes(b"ledger"),
                    Digest32::of_bytes(b"observer"),
                    Digest32::of_bytes(b"predecessor"),
                    r#"{"observation":"fixture"}"#.to_string(),
                )
                .unwrap();
                control.begin_native_capture(capture).unwrap();
            }
        }
        let native = control.native_record("request-1").unwrap().clone();
        let capture = control.native_capture_record("request-1").unwrap().cloned();
        let material = control.native_turn_material("request-1").unwrap().cloned();
        let before = owned_bytes(&mut control.file).unwrap();
        let mut stages = Vec::new();
        let mut failpoint = |stage| {
            stages.push(stage);
            Ok(())
        };
        assert_eq!(
            control.compact_native_journal_with_failpoint(NOW, &mut failpoint),
            Err(Error::InvalidTransition)
        );
        assert!(stages.is_empty());
        assert!(!sibling_directory(&paths.journal, "archive").exists());
        assert!(!sibling_directory(&paths.journal, "checkpoints").exists());
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        assert_eq!(control.native_record("request-1"), Some(&native));

        // Admission must retain the old capacity error even when maintenance
        // could otherwise be attempted. The real pending reservation counts.
        let pending =
            control.capture.pending_response_bytes() + control.material.pending_completion_bytes();
        assert!(pending > 0);
        let actual_bytes = control.journal_bytes;
        let all_reserved = control.all_reserved_bytes().unwrap();
        assert_eq!(all_reserved, control.reserved_headroom_bytes + pending);
        // Q admission reserves each family's actual liability. Dispatch's
        // larger compaction headroom is a different boundary. Place this
        // fixture one byte beyond admission only after mixed pending work
        // is included, while the native-only liability still fits.
        control.journal_bytes =
            crate::durable_control::MAX_JOURNAL_BYTES - all_reserved - TERMINAL_HEADROOM_BYTES + 1;
        assert!(
            control.journal_bytes + control.reserved_headroom_bytes + TERMINAL_HEADROOM_BYTES
                <= crate::durable_control::MAX_JOURNAL_BYTES
        );
        assert_eq!(
            control.reserve_native(request("request-2"), /*maximum_in_flight*/ 1),
            Err(Error::CapacityExceeded)
        );
        control.journal_bytes = actual_bytes;
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        assert!(!sibling_directory(&paths.journal, "archive").exists());
        assert!(!sibling_directory(&paths.journal, "checkpoints").exists());
        // A logical refusal must not poison the same owner.
        assert_eq!(
            control
                .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
                .unwrap(),
            native
        );
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&native));
        assert_eq!(
            reopened.native_capture_record("request-1").unwrap(),
            capture.as_ref()
        );
        assert_eq!(
            reopened.native_turn_material("request-1").unwrap(),
            material.as_ref()
        );
    }
}

#[test]
fn pure_native_checkpoint_keeps_legacy_record_digest_and_exclusive_owner() {
    let paths = TestPaths::new("legacy-pure-checkpoint");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let stopped = control
        .stop_native_before_dispatch("request-1", "proven-unsent".to_string())
        .unwrap();
    let legacy = legacy_record_bytes(&stopped);
    let digest = native_capture_record_digest_v1(&stopped).unwrap();
    let receipt = control.compact_native_journal().unwrap();
    assert_eq!(receipt.generation, 1);
    assert_eq!(control.native_record("request-1"), Some(&stopped));
    assert_eq!(
        serde_json::to_vec(control.native_record("request-1").unwrap()).unwrap(),
        legacy
    );
    assert!(matches!(
        DurableInferenceControl::open(&paths.journal, /*capacity*/ 8),
        Err(Error::WriterUnavailable)
    ));
    drop(control);
    let mut reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&stopped));
    assert_eq!(
        native_capture_record_digest_v1(reopened.native_record("request-1").unwrap()).unwrap(),
        digest
    );
    reopened
        .reserve_native(request("request-2"), /*maximum_in_flight*/ 1)
        .unwrap();
}

#[test]
fn authorized_cancelled_terminal_retry_preserves_protected_metadata_without_append() {
    let paths = TestPaths::new("authorized-cancel-retry");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    control.cancel_native("request-1").unwrap();
    let observed = terminal_output("thread-1", "turn-1", "private terminal answer");
    let settled = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            observed.clone(),
            /*protected_output*/ None,
        )
        .unwrap();
    assert_eq!(
        settled.observation.as_ref().unwrap().boundary_status,
        NativeBoundaryStatus::Cancelled
    );
    assert!(!settled.observation.as_ref().unwrap().succeeded());
    assert!(settled.protected_output.is_some());
    let before = owned_bytes(&mut control.file).unwrap();
    let retry = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            observed,
            /*protected_output*/ None,
        )
        .unwrap();
    assert_eq!(retry, settled);
    assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
    let encoded = serde_json::to_vec(&settled).unwrap();
    assert_eq!(
        serde_json::from_slice::<NativeRunRecord>(&encoded).unwrap(),
        settled
    );
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&settled));
}

fn authority_with_output_policy(
    request_id: &str,
    storage_mode: OutputStorageMode,
    delete_after_unix_ms: u64,
) -> AuthorityFixture {
    let mut fixture = authority_fixture(request_id);
    let mut policy = fixture.plan.output_policy().clone();
    policy.maximum_retention_ms = 3_000;
    policy.delete_after_unix_ms = delete_after_unix_ms;
    policy.storage_mode = storage_mode;
    if storage_mode == OutputStorageMode::ExternalEncrypted {
        policy.encryption_key_id = Some("kms-key-1".to_string());
        policy.encrypted_store_namespace = Some("vault-output".to_string());
    }
    let bundle = ExecutionAuthorityBundle {
        schema_version: 1,
        request_id: request_id.to_string(),
        principal_id: fixture.plan.principal_id().to_string(),
        manifest: fixture.plan.manifest().clone(),
        quota_lease: fixture.plan.quota_lease().clone(),
        resource_lease: fixture.plan.resource_lease().clone(),
        output_policy: policy,
    };
    let message = bundle.signing_bytes().unwrap();
    let signed = SignedExecutionAuthorityBundle {
        bundle,
        signatures: [
            ("manifest-key", "manifest-authority", [1; 32]),
            ("quota-key", "quota-authority", [2; 32]),
            ("resource-key", "resource-authority", [3; 32]),
            ("data-key", "data-authority", [4; 32]),
        ]
        .into_iter()
        .map(|(key_id, signer_id, secret)| {
            signature(
                key_id,
                signer_id,
                &SigningKey::from_bytes(&secret),
                &message,
            )
        })
        .collect(),
    };
    fixture.plan = verify_execution_plan(NOW, &fixture.trust, &signed).unwrap();
    fixture
}

#[test]
fn expired_dispatch_lease_preserves_cancelled_and_owner_lost_terminal_facts() {
    for owner_lost in [false, true] {
        let paths = TestPaths::new(if owner_lost {
            "expired-owner-loss"
        } else {
            "expired-cancel"
        });
        let fixture =
            authority_with_output_policy("request-1", OutputStorageMode::DigestOnly, NOW + 2_000);
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
        let mut observed =
            terminal_output("thread-1", "turn-1", "terminal output already observed");
        if owner_lost {
            observed.owner_authority = NativeOwnerAuthority::Lost {
                reason: "owner lease lost after dispatch".to_string(),
            };
        } else {
            control.cancel_native("request-1").unwrap();
        }
        let after_lease = NOW + 1_001;
        assert!(fixture.plan.assert_valid_at(after_lease).is_err());
        assert_eq!(
            control.dispatch_native_authorized(
                "request-1",
                dispatch("thread-1"),
                &fixture.plan,
                after_lease
            ),
            Err(Error::InvalidTime)
        );
        let settled = control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_lease,
                observed.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        assert_eq!(settled.state, NativeReservationState::Released);
        assert!(!settled.observation.as_ref().unwrap().succeeded());
        assert_eq!(
            settled.observation.as_ref().unwrap().owner_authority,
            observed.owner_authority
        );
        if !owner_lost {
            assert_eq!(
                settled.observation.as_ref().unwrap().boundary_status,
                NativeBoundaryStatus::Cancelled
            );
        }
        assert!(settled.protected_output.is_some());
        let before = owned_bytes(&mut control.file).unwrap();
        assert_eq!(
            control
                .settle_native_authorized(
                    "request-1",
                    &fixture.plan,
                    after_lease,
                    observed.clone(),
                    /*protected_output*/ None
                )
                .unwrap(),
            settled
        );
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        if owner_lost {
            observed.owner_authority = NativeOwnerAuthority::ObservedReady;
            assert_eq!(
                control.settle_native_authorized(
                    "request-1",
                    &fixture.plan,
                    after_lease,
                    observed,
                    /*protected_output*/ None
                ),
                Err(Error::Conflict)
            );
            assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        }
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&settled));
    }
}

#[test]
fn expired_data_policy_retains_empty_owner_loss_without_renewing_output_authority() {
    let paths = TestPaths::new("expired-policy-owner-loss");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let mut observed = indeterminate_output("thread-1", "turn-1");
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner loss already observed".to_string(),
    };
    let after_policy = NOW + 1_001;
    assert!(fixture.plan.assert_valid_at(after_policy).is_err());
    let held = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            observed.clone(),
            /*protected_output*/ None,
        )
        .unwrap();
    assert_eq!(held.state, NativeReservationState::Indeterminate);
    assert_eq!(held.protected_output, None);
    assert_eq!(
        held.observation.as_ref().unwrap().owner_authority,
        observed.owner_authority
    );
    assert!(!held.observation.as_ref().unwrap().succeeded());
    let before = owned_bytes(&mut control.file).unwrap();
    assert_eq!(
        control.dispatch_native_authorized(
            "request-1",
            dispatch("thread-1"),
            &fixture.plan,
            after_policy
        ),
        Err(Error::InvalidTime)
    );
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            observed,
            /*protected_output*/ None
        ),
        Err(Error::Conflict)
    );
    let mut terminal = terminal_output("thread-1", "turn-1", "data after retention expired");
    terminal.owner_authority = held.observation.as_ref().unwrap().owner_authority.clone();
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            terminal,
            /*protected_output*/ None
        ),
        Err(Error::InvalidIdentity("native output policy"))
    );
    assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
    assert_eq!(control.native_record("request-1"), Some(&held));
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&held));
}

#[test]
fn live_empty_terminal_needs_no_fabricated_output_object() {
    for storage_mode in [
        OutputStorageMode::DigestOnly,
        OutputStorageMode::ExternalEncrypted,
    ] {
        let paths = TestPaths::new("empty-live-terminal");
        let fixture = authority_with_output_policy("request-1", storage_mode, NOW + 1_000);
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
        let observed = terminal_output("thread-1", "turn-1", "");
        let before = owned_bytes(&mut control.file).unwrap();
        assert_eq!(
            control.settle_native("request-1", observed.clone()),
            Err(Error::InvalidIdentity("native protected output"))
        );
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        let settled = control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                NOW,
                observed.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        assert_eq!(settled.state, NativeReservationState::Released);
        assert_eq!(settled.observation, Some(observed));
        assert!(settled.observation.as_ref().unwrap().succeeded());
        assert_eq!(settled.protected_output, None);
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&settled));
    }
}

#[test]
fn expired_empty_terminal_is_quarantined_and_reopens_without_output_authority() {
    for storage_mode in [
        OutputStorageMode::DigestOnly,
        OutputStorageMode::ExternalEncrypted,
    ] {
        let paths = TestPaths::new("empty-expired-terminal");
        let fixture = authority_with_output_policy("request-1", storage_mode, NOW + 1_000);
        let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
        control.cancel_native("request-1").unwrap();
        let after_policy = NOW + 1_001;
        let mut lost = indeterminate_output("thread-1", "turn-1");
        lost.owner_authority = NativeOwnerAuthority::Lost {
            reason: "owner lost before terminal observation".to_string(),
        };
        control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_policy,
                lost.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        let mut observed = terminal_output("thread-1", "turn-1", "");
        observed.owner_authority = lost.owner_authority;
        let before_rejections = owned_bytes(&mut control.file).unwrap();
        let mut wrong_turn = observed.clone();
        wrong_turn.turn_id = "other-turn".to_string();
        assert_eq!(
            control.settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_policy,
                wrong_turn,
                /*protected_output*/ None
            ),
            Err(Error::AssignmentMismatch)
        );
        let mut oversized_reason = observed.clone();
        oversized_reason.stop_reason = Some("x".repeat(4097));
        assert_eq!(
            control.settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_policy,
                oversized_reason,
                /*protected_output*/ None
            ),
            Err(Error::CapacityExceeded)
        );
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before_rejections);
        let settled = control
            .settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_policy,
                observed.clone(),
                /*protected_output*/ None,
            )
            .unwrap();
        assert_eq!(settled.state, NativeReservationState::Released);
        assert!(settled.cancel_requested);
        assert_eq!(settled.protected_output, None);
        let actual = settled.observation.as_ref().unwrap();
        assert!(actual.terminal_observed);
        assert!(actual.output.is_empty());
        assert_eq!(actual.status, observed.status);
        assert_eq!(actual.turn_id, observed.turn_id);
        assert_eq!(actual.owner_authority, observed.owner_authority);
        assert_eq!(
            actual.codex_terminal_correlation_digest,
            observed.codex_terminal_correlation_digest
        );
        assert_eq!(actual.boundary_status, NativeBoundaryStatus::Quarantined);
        assert!(
            actual
                .stop_reason
                .as_ref()
                .unwrap()
                .contains("output data policy expired")
        );
        assert!(actual.stop_reason.as_ref().unwrap().len() <= 4096);
        assert!(!actual.succeeded());
        let before = owned_bytes(&mut control.file).unwrap();
        assert_eq!(
            control
                .settle_native_authorized(
                    "request-1",
                    &fixture.plan,
                    after_policy,
                    observed.clone(),
                    /*protected_output*/ None
                )
                .unwrap(),
            settled
        );
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        observed.owner_authority = NativeOwnerAuthority::ObservedReady;
        assert_eq!(
            control.settle_native_authorized(
                "request-1",
                &fixture.plan,
                after_policy,
                observed,
                /*protected_output*/ None
            ),
            Err(Error::Conflict)
        );
        assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        drop(control);
        let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native_record("request-1"), Some(&settled));
    }
}

#[test]
fn expired_encrypted_reference_is_rejected_before_any_journal_append() {
    let paths = TestPaths::new("expired-encrypted-reference");
    let fixture = authority_with_output_policy(
        "request-1",
        OutputStorageMode::ExternalEncrypted,
        NOW + 1_000,
    );
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let observed = terminal_output(
        "thread-1",
        "turn-1",
        "plaintext protected while policy was live",
    );
    let protected = ProtectedOutput::external_encrypted(
        NOW,
        fixture.plan.output_policy(),
        observed.output.as_bytes(),
        "vault-output/ciphertext-1".to_string(),
        "a".repeat(64),
    )
    .unwrap();
    let before = owned_bytes(&mut control.file).unwrap();
    let record = control.native_record("request-1").unwrap().clone();
    let after_policy = NOW + 1_001;
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            observed.clone(),
            Some(protected.clone())
        ),
        Err(Error::InvalidIdentity("native output policy"))
    );
    let mut empty = observed.clone();
    empty.output.clear();
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            empty,
            Some(protected)
        ),
        Err(Error::InvalidIdentity("native output policy"))
    );
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            after_policy,
            observed,
            /*protected_output*/ None
        ),
        Err(Error::InvalidIdentity("native output policy"))
    );
    assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
    assert_eq!(control.native_record("request-1"), Some(&record));
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&record));
}

#[path = "native_control_v2_stop_reason_tests.rs"]
mod stop_reason;
