use super::*;
use crate::provider_receipt::ProviderReceiptVerifier;
use crate::provider_receipt::ProviderTerminalReceiptClaims;
use crate::provider_receipt::SignedProviderTerminalReceipt;
use crate::provider_receipt::provider_receipt_semantic_digest;
use crate::provider_receipt::provider_receipt_signing_bytes;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use sha2::Digest;

fn fixture(directory: &std::path::Path) -> Result<(AppServerModelDriver, DurableInferenceControl)> {
    let driver = AppServerModelDriver::new(NativeWorkerConfig {
        agentd_socket: directory.join("nonexistent-socket"),
        agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001")?,
        generation: 1,
        model: "model.1".to_string(),
        timeout: Duration::from_secs(/*secs*/ 5),
    })?;
    let mut control =
        DurableInferenceControl::open(&directory.join("control.journal"), /*capacity*/ 8)?;
    let request = codex_hepta_infer_core::durable_control::native::NativeRequest {
        request_id: "request.1".to_string(),
        principal_id: driver.config.agent_id.to_string(),
        worker_generation: 1,
        model: "model.1".to_string(),
        payload_digest: "5".repeat(64),
    };
    control.reserve_native(request, /*maximum_in_flight*/ 1)?;
    let payload_digest: Digest32 = "3".repeat(64).parse()?;
    let intent = CodexOperationIntent {
        operation_id: StableId::new(format!("native:{}", Digest32::of_bytes(b"request.1")))?,
        thread_id: StableId::new("thread.1")?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest,
        lease_payload_digest: payload_digest,
        // A historical deadline, never a new execution permission.
        deadline_ms: 1,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: "5".repeat(64).parse()?,
            agent_generation: Generation::new(1)?,
            session_id: StableId::new("session.1")?,
            client_user_message_id: StableId::new("request.1")?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&vec![UserInput::Text {
                text: "original prompt".to_string(),
                text_elements: Vec::new(),
            }])?),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
            app_server_version: "1.0.0".to_string(),
            codex_home_digest: "6".repeat(64).parse()?,
            connection_id: 7,
        }),
    };
    control.dispatch_native(
        "request.1",
        NativeDispatch {
            thread_id: "thread.1".to_string(),
            model_provider: "provider.1".to_string(),
            context_digest: "1".repeat(64),
            owner_context_digest: Some("2".repeat(64)),
            codex_payload_digest: Some("3".repeat(64)),
            codex_request_digest: Some(codex_request_digest(&intent).to_string()),
            app_server_version: Some("1.0.0".to_string()),
            protocol_id: Some(APP_SERVER_V2_PROTOCOL_ID.to_string()),
            codex_source_admission_digest: Some("5".repeat(64)),
            codex_home_digest: Some("6".repeat(64)),
            codex_connection_id: Some(7),
            codex_session_id: Some("session.1".to_string()),
            codex_deadline_ms: Some(1),
            codex_authority_epoch: Some(3),
            codex_revocation_revision: Some(4),
            codex_revocation_head_sha256: Some("7".repeat(64)),
            codex_authority_witness_sha256: Some("8".repeat(64)),
        },
    )?;
    control.native_started("request.1", "turn.1".to_string())?;
    control.settle_native(
        "request.1",
        NativeRunOutput {
            thread_id: "thread.1".to_string(),
            turn_id: "turn.1".to_string(),
            model: "model.1".to_string(),
            model_provider: "provider.1".to_string(),
            status: NativeRunStatus::Indeterminate,
            boundary_status: NativeBoundaryStatus::Indeterminate,
            output: String::new(),
            observed_output_tokens: None,
            terminal_observed: false,
            stop_reason: Some("transport lost".to_string()),
            owner_authority: NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: None,
        },
    )?;
    Ok((driver, control))
}

fn signed_terminal(
    record: &NativeRunRecord,
    issued_at_ms: u64,
    expires_at_ms: u64,
) -> Result<VerifiedProviderTerminalReceipt> {
    let signer = SigningKey::from_bytes(&[42; 32]);
    let dispatch = record.dispatch.as_ref().ok_or("missing fixture dispatch")?;
    let mut claims = ProviderTerminalReceiptClaims {
        schema_version: 1,
        issuer: "provider.receipts".to_string(),
        authority_epoch: 9,
        receipt_id: "receipt.1".to_string(),
        request_id: record.request.request_id.clone(),
        principal_id: record.request.principal_id.clone(),
        worker_generation: record.request.worker_generation,
        model: record.request.model.clone(),
        thread_id: dispatch.thread_id.clone(),
        turn_id: record.turn_id.clone().ok_or("missing fixture turn")?,
        model_provider: dispatch.model_provider.clone(),
        codex_request_digest: dispatch
            .codex_request_digest
            .clone()
            .ok_or("missing request digest")?,
        codex_payload_digest: dispatch
            .codex_payload_digest
            .clone()
            .ok_or("missing payload digest")?,
        codex_source_admission_digest: dispatch
            .codex_source_admission_digest
            .clone()
            .ok_or("missing source digest")?,
        terminal_correlation_digest: "9".repeat(64),
        status: NativeRunStatus::Completed,
        output: "provider output".to_string(),
        output_sha256: format!("{:x}", sha2::Sha256::digest(b"provider output")),
        observed_output_tokens: Some(0),
        stop_reason: None,
        issued_at_ms,
        expires_at_ms,
        semantic_digest: String::new(),
    };
    claims.semantic_digest = provider_receipt_semantic_digest(&claims)?;
    let signed = SignedProviderTerminalReceipt {
        signature: signer
            .sign(&provider_receipt_signing_bytes(&claims)?)
            .to_bytes()
            .to_vec(),
        claims,
    };
    let verifier = ProviderReceiptVerifier::new(
        "provider.receipts".to_string(),
        /*authority_epoch*/ 9,
        signer.verifying_key().to_bytes(),
        /*maximum_validity_ms*/ 10_000,
    )?;
    Ok(verifier.verify_at(&signed, issued_at_ms)?)
}

#[tokio::test]
async fn original_deadline_does_not_prevent_exact_completed_recovery_or_allow_prompt_drift()
-> Result<()> {
    let directory = tempfile::tempdir()?;
    let (driver, mut control) = fixture(directory.path())?;
    let now = unix_time_ms()?;
    let before = control
        .native_record("request.1")
        .cloned()
        .ok_or("missing request")?;
    let receipt = signed_terminal(&before, now - 1, now + 9_000)?;
    let completed = driver.resolve_with_provider_receipt(&mut control, "request.1", &receipt)?;
    assert_eq!(completed.output.status, NativeRunStatus::Completed);
    assert_eq!(completed.output.observed_output_tokens, Some(0));
    assert_eq!(
        completed.output.owner_authority,
        NativeOwnerAuthority::ObservedReady
    );
    let settled = control.native_record("request.1").cloned();
    let replayed = driver
        .resolve_indeterminate(&mut control, "request.1", "original prompt")
        .await?;
    assert_eq!(replayed, completed.output);
    assert_eq!(control.native_record("request.1").cloned(), settled);
    assert!(
        driver
            .resolve_indeterminate(&mut control, "request.1", "different prompt")
            .await
            .is_err()
    );
    assert_eq!(control.native_record("request.1").cloned(), settled);
    assert_eq!(
        driver.resolve_with_provider_receipt(&mut control, "request.1", &receipt)?,
        completed
    );
    drop(control);
    let reopened = DurableInferenceControl::open(
        &directory.path().join("control.journal"),
        /*capacity*/ 8,
    )?;
    assert_eq!(reopened.native_record("request.1").cloned(), settled);
    Ok(())
}

#[test]
fn recovery_checks_actual_driver_identity_and_receipt_window_before_mutation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let (driver, mut control) = fixture(directory.path())?;
    let before = control
        .native_record("request.1")
        .cloned()
        .ok_or("missing request")?;
    let now = unix_time_ms()?;
    let valid = signed_terminal(&before, now - 1, now + 9_000)?;
    let stale = signed_terminal(
        &before, /*issued_at_ms*/ 100, /*expires_at_ms*/ 1_000,
    )?;
    assert!(
        driver
            .resolve_with_provider_receipt(&mut control, "request.1", &stale)
            .is_err()
    );
    for variant in 0..3 {
        let mut config = NativeWorkerConfig {
            agentd_socket: directory.path().join("nonexistent-socket"),
            agent_id: driver.config.agent_id.clone(),
            generation: driver.config.generation,
            model: driver.config.model.clone(),
            timeout: driver.config.timeout,
        };
        match variant {
            0 => config.generation += 1,
            1 => config.model = "other-model".to_string(),
            _ => config.agent_id = AgentId::parse("00000000-0000-4000-8000-000000000002")?,
        }
        let other = AppServerModelDriver::new(config)?;
        assert!(
            other
                .resolve_with_provider_receipt(&mut control, "request.1", &valid)
                .is_err()
        );
        assert_eq!(control.native_record("request.1"), Some(&before));
    }
    assert!(
        driver
            .resolve_with_provider_receipt(&mut control, "missing", &valid)
            .is_err()
    );
    assert_eq!(control.native_record("request.1"), Some(&before));
    Ok(())
}

#[test]
fn provider_resolution_keeps_current_cancellation_and_lost_owner_normalization() -> Result<()> {
    for cancel in [false, true] {
        let directory = tempfile::tempdir()?;
        let (driver, mut control) = fixture(directory.path())?;
        let mut lost = control
            .native_record("request.1")
            .and_then(|record| record.observation.clone())
            .ok_or("missing observation")?;
        lost.owner_authority = NativeOwnerAuthority::Lost {
            reason: "owner lost".to_string(),
        };
        control.settle_native("request.1", lost.clone())?;
        if cancel {
            control.cancel_native("request.1")?;
        }
        let before = control
            .native_record("request.1")
            .cloned()
            .ok_or("missing request")?;
        let now = unix_time_ms()?;
        let receipt = signed_terminal(&before, now - 1, now + 9_000)?;
        let resolved = driver.resolve_with_provider_receipt(&mut control, "request.1", &receipt)?;
        assert_eq!(resolved.output.owner_authority, lost.owner_authority);
        assert_eq!(resolved.output.observed_output_tokens, Some(0));
        assert!(resolved.output.terminal_observed);
        assert!(!resolved.output.succeeded());
        assert_eq!(
            resolved.output.boundary_status,
            if cancel {
                NativeBoundaryStatus::Cancelled
            } else {
                NativeBoundaryStatus::Succeeded
            },
        );
        let after = control.native_record("request.1").ok_or("missing result")?;
        assert_eq!(after.dispatch, before.dispatch);
        assert_eq!(after.turn_id, before.turn_id);
        assert_eq!(after.cancel_requested, cancel);
    }
    Ok(())
}
