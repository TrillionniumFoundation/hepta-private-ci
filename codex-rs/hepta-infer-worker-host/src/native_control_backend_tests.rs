use super::NativeExecutionAuthority;
use super::NativeRunControl;
use super::Result;
use super::unix_time_ms;
use crate::NativeJournalWriterActor;
use crate::control_actor::NativeControlActorError;
use crate::control_actor_signed_fixture as fixture;
use crate::control_port::NativeControlPortError;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn authorized_request_and_exact_dispatch_fail_before_unrelated_effects() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let actor = NativeJournalWriterActor::spawn(directory.path().join("journal"), 64)?;
    let mut handle = actor.handle();
    let plan = fixture::plan("exact", unix_time_ms()?);
    let mut control = NativeRunControl::Authorized {
        control: &mut handle,
        authority: NativeExecutionAuthority {
            plan: &plan,
            output_protector: None,
        },
    };
    let mut wrong = fixture::request("exact");
    wrong.payload_digest = "9".repeat(64);
    assert!(control.reserve_native(wrong, 1).await.is_err());
    assert!(control.native_record("exact").await?.is_none());
    let record = control.reserve_native(fixture::request("exact"), 1).await?;
    assert!(
        control
            .bind_execution(record)
            .await?
            .execution_binding
            .is_some()
    );
    let dispatch = fixture::dispatch("thread-exact");
    let (_, abort) = control
        .dispatch_native_with_pre_effect_abort("exact", dispatch.clone())
        .await?;
    control.verify_dispatch("exact", &dispatch).await?;
    let mut drifted = dispatch;
    drifted.context_digest = "b".repeat(64);
    assert!(control.verify_dispatch("exact", &drifted).await.is_err());
    let stopped = control
        .abort_native_before_effect(abort, "no effect was sent".to_string())
        .await?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(
        stopped.pre_dispatch_stop.as_deref(),
        Some("no effect was sent")
    );
    drop(handle);
    actor.shutdown().await?;
    directory.close()?;
    Ok(())
}

#[tokio::test]
async fn authorized_live_result_keeps_durable_cancellation_and_storage_policy() -> Result<()> {
    for cancelled in [false, true] {
        let directory = tempfile::tempdir()?;
        let journal = directory.path().join("journal");
        let actor = NativeJournalWriterActor::spawn(journal.clone(), 64)?;
        let mut handle = actor.handle();
        let plan = fixture::plan("settled", unix_time_ms()?);
        let mut control = NativeRunControl::Authorized {
            control: &mut handle,
            authority: NativeExecutionAuthority {
                plan: &plan,
                output_protector: None,
            },
        };
        let record = control
            .reserve_native(fixture::request("settled"), 1)
            .await?;
        control.bind_execution(record).await?;
        let (_, abort) = control
            .dispatch_native_with_pre_effect_abort("settled", fixture::dispatch("thread-settled"))
            .await?;
        drop(abort);
        control
            .native_started("settled", "turn-1".to_string())
            .await?;
        if cancelled {
            control.cancel_native("settled").await?;
        }
        let plaintext = "only the fresh successful caller may receive this text";
        let record = control
            .settle_native(
                "settled",
                fixture::terminal_output("thread-settled", "turn-1", plaintext),
            )
            .await?;
        assert!(record.protected_output.is_some());
        assert!(record.observation.as_ref().is_some_and(|output| {
            output.output.starts_with("hepta-protected-output-v1:")
                && !output.output.contains(plaintext)
        }));
        let live = super::super::control::normalized_live_output(
            record,
            Some((
                plaintext.to_string(),
                plan.output_policy().delete_after_unix_ms,
            )),
        )?;
        assert_eq!(live.succeeded(), !cancelled);
        if cancelled {
            assert_eq!(live.boundary_status, NativeBoundaryStatus::Cancelled);
            assert!(live.output.is_empty());
        } else {
            assert_eq!(live.output, plaintext);
        }
        drop(handle);
        actor.shutdown().await?;
        assert!(!std::fs::read_to_string(&journal)?.contains(plaintext));
        directory.close()?;
    }
    Ok(())
}

#[tokio::test]
async fn authorized_owner_loss_is_retained_without_partial_plaintext() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), 64)?;
    let mut handle = actor.handle();
    let plan = fixture::plan("lost", unix_time_ms()?);
    let mut control = NativeRunControl::Authorized {
        control: &mut handle,
        authority: NativeExecutionAuthority {
            plan: &plan,
            output_protector: None,
        },
    };
    let record = control.reserve_native(fixture::request("lost"), 1).await?;
    control.bind_execution(record).await?;
    let (_, abort) = control
        .dispatch_native_with_pre_effect_abort("lost", fixture::dispatch("thread-lost"))
        .await?;
    drop(abort);
    control.native_started("lost", "turn-1".to_string()).await?;
    let mut partial = fixture::terminal_output("thread-lost", "turn-1", "partial-private-text");
    partial.status = NativeRunStatus::Indeterminate;
    partial.terminal_observed = false;
    partial.boundary_status = NativeBoundaryStatus::Quarantined;
    partial.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner changed".to_string(),
    };
    partial.codex_terminal_correlation_digest = None;
    let recorded = control
        .settle_observation_before_cleanup("lost", partial)
        .await?;
    assert!(
        recorded
            .observation
            .as_ref()
            .is_some_and(|output| output.output.is_empty()
                && matches!(output.owner_authority, NativeOwnerAuthority::Lost { .. }))
    );
    let mut later = fixture::terminal_output("thread-lost", "turn-1", "later-private-text");
    // A fresh provider result cannot restore authority after durable owner loss.
    let rejected = control
        .settle_native("lost", later.clone())
        .await
        .expect_err("late provider readiness cannot erase retained owner loss");
    assert!(matches!(
        rejected.downcast_ref::<NativeControlPortError>(),
        Some(NativeControlPortError::Actor(NativeControlActorError::Control(reason)))
            if reason == "Conflict"
    ));
    assert_eq!(control.native_record("lost").await?, Some(recorded.clone()));
    // The real recovery caller carries the retained owner and boundary into
    // the late terminal observation before invoking authorized settlement.
    super::super::retain_reconciled_native_facts(&mut later, recorded.observation.as_ref());
    let settled = control.settle_native("lost", later).await?;
    let output = super::super::control::normalized_live_output(
        settled,
        Some((
            "later-private-text".to_string(),
            plan.output_policy().delete_after_unix_ms,
        )),
    )?;
    assert!(matches!(
        output.owner_authority,
        NativeOwnerAuthority::Lost { .. }
    ));
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Quarantined);
    assert!(!output.succeeded());
    assert!(output.output.is_empty());
    drop(handle);
    actor.shutdown().await?;
    let journal_text = std::fs::read_to_string(&journal)?;
    assert!(!journal_text.contains("partial-private-text"));
    assert!(!journal_text.contains("later-private-text"));
    directory.close()?;
    Ok(())
}

#[test]
fn output_protection_failure_keeps_terminal_and_owner_loss_facts() {
    let mut observed = fixture::terminal_output("thread-protection", "turn-1", "private-text");
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner changed".to_string(),
    };
    observed.stop_reason = Some(PROVIDER_REASON_SENTINEL.to_string());
    let quarantined = super::quarantine_output_protection_failure(observed.clone());
    assert!(quarantined.terminal_observed);
    assert_eq!(quarantined.status, observed.status);
    assert_eq!(quarantined.owner_authority, observed.owner_authority);
    assert_eq!(
        quarantined.codex_terminal_correlation_digest,
        observed.codex_terminal_correlation_digest
    );
    assert_eq!(
        quarantined.observed_output_tokens,
        observed.observed_output_tokens
    );
    assert_eq!(
        quarantined.boundary_status,
        NativeBoundaryStatus::Quarantined
    );
    assert!(quarantined.output.is_empty());
    assert!(!quarantined.succeeded());
    assert_eq!(
        quarantined.stop_reason.as_deref(),
        Some(super::OUTPUT_PROTECTION_FAILURE),
    );
    assert!(
        !serde_json::to_string(&quarantined)
            .unwrap()
            .contains(PROVIDER_REASON_SENTINEL)
    );
}

#[test]
fn plaintext_disclosure_rechecks_expiry_after_the_durable_reply() -> Result<()> {
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    const THEN: u64 = 1_000_000;
    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("reply-expiry.journal");
    let mut owner = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let plan = fixture::plan("reply-expiry", THEN);
    let plaintext = "reply-expiry-private-sentinel";
    owner.reserve_native(
        fixture::request("reply-expiry"),
        /*maximum_in_flight*/ 1,
    )?;
    owner.bind_native_execution("reply-expiry", &plan, THEN)?;
    owner.dispatch_native_authorized(
        "reply-expiry",
        fixture::dispatch("thread-reply"),
        &plan,
        THEN,
    )?;
    owner.native_started("reply-expiry", "turn-reply".to_string())?;
    let persisted = owner.settle_native_authorized(
        "reply-expiry",
        &plan,
        THEN + 1,
        fixture::terminal_output("thread-reply", "turn-reply", plaintext),
        /*protected_output*/ None,
    )?;
    assert!(persisted.observation.as_ref().unwrap().succeeded());
    assert!(unix_time_ms()? >= plan.output_policy().delete_after_unix_ms);
    let visible = super::super::control::normalized_live_output(
        persisted.clone(),
        Some((
            plaintext.to_string(),
            plan.output_policy().delete_after_unix_ms,
        )),
    )?;
    let mut expected = persisted.observation.clone().unwrap();
    expected.output.clear();
    assert_eq!(visible, expected);
    assert!(visible.terminal_observed);
    assert!(visible.output.is_empty());
    // A later disclosure check does not rewrite the real earlier completion.
    assert_eq!(owner.native_record("reply-expiry"), Some(&persisted));
    drop(owner);
    assert!(!std::fs::read_to_string(&journal)?.contains(plaintext));
    directory.close()?;
    Ok(())
}

const VAULT_SENTINEL: &str = "private-vault-error-sentinel-must-not-escape";
const PROVIDER_REASON_SENTINEL: &str = "private-provider-stop-reason-must-not-escape";

const WITHHELD_REASON: &str = "native execution stop reason withheld by output policy";

struct EchoingProtector;

impl crate::NativeOutputProtector for EchoingProtector {
    fn protect<'a>(
        &'a self,
        _plan: &'a codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan,
        plaintext: &'a [u8],
        _now_unix_ms: u64,
    ) -> crate::NativeOutputProtectionFuture<'a> {
        Box::pin(async move {
            assert_eq!(plaintext, VAULT_SENTINEL.as_bytes());
            Err(format!("untrusted vault denial echoes {VAULT_SENTINEL}"))
        })
    }
}

#[tokio::test]
async fn protector_error_cannot_echo_plaintext_into_return_or_durable_terminal() -> Result<()> {
    use codex_hepta_infer_core::control_contracts::OutputStorageMode;
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("protector-error.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8)?;
    let mut handle = actor.handle();
    let plan = fixture::plan_with_storage(
        "protector-error",
        unix_time_ms()?,
        OutputStorageMode::ExternalEncrypted,
    );
    let protector = EchoingProtector;
    let mut control = NativeRunControl::Authorized {
        control: &mut handle,
        authority: NativeExecutionAuthority {
            plan: &plan,
            output_protector: Some(&protector),
        },
    };
    let reserved = control
        .reserve_native(
            fixture::request("protector-error"),
            /*maximum_in_flight*/ 1,
        )
        .await?;
    control.bind_execution(reserved).await?;
    let (_, abort) = control
        .dispatch_native_with_pre_effect_abort(
            "protector-error",
            fixture::dispatch("thread-protector"),
        )
        .await?;
    drop(abort);
    control
        .native_started("protector-error", "turn-protector".to_string())
        .await?;
    let mut output = fixture::terminal_output("thread-protector", "turn-protector", VAULT_SENTINEL);
    output.owner_authority = NativeOwnerAuthority::Lost {
        reason: "original owner lost".to_string(),
    };
    output.stop_reason = Some(PROVIDER_REASON_SENTINEL.to_string());
    let original = output.clone();
    let error = control
        .settle_native("protector-error", output)
        .await
        .unwrap_err()
        .to_string();
    assert_eq!(error, super::OUTPUT_PROTECTION_FAILURE);
    assert!(!error.contains(VAULT_SENTINEL));
    assert!(!error.contains(PROVIDER_REASON_SENTINEL));
    let record = control.native_record("protector-error").await?.unwrap();
    let observed = record.observation.as_ref().unwrap();
    assert_eq!(record.state, NativeReservationState::Released);
    assert!(record.protected_output.is_none());
    let mut expected = original;
    expected.output.clear();
    expected.boundary_status = NativeBoundaryStatus::Quarantined;
    expected.stop_reason = Some(WITHHELD_REASON.to_string());
    assert_eq!(observed, &expected);
    assert!(observed.terminal_observed);
    assert!(!observed.succeeded());
    assert!(observed.output.is_empty());
    assert!(!serde_json::to_string(&record)?.contains(VAULT_SENTINEL));
    assert!(!serde_json::to_string(&record)?.contains(PROVIDER_REASON_SENTINEL));
    drop(handle);
    actor.shutdown().await?;
    assert!(!std::fs::read_to_string(&journal)?.contains(VAULT_SENTINEL));
    assert!(!std::fs::read_to_string(&journal)?.contains(PROVIDER_REASON_SENTINEL));
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("protector-error"), Some(&record));
    drop(reopened);
    directory.close()?;
    Ok(())
}

#[cfg(unix)]
#[tokio::test]
async fn unix_vault_denial_returns_only_a_stable_local_error() -> Result<()> {
    use crate::NativeOutputProtector;
    use codex_hepta_infer_core::control_contracts::OutputStorageMode;
    use std::os::unix::fs::PermissionsExt;
    use tokio::io::AsyncReadExt;
    use tokio::io::AsyncWriteExt;
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let socket = directory.path().join("vault.sock");
    let listener = tokio::net::UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let plan = fixture::plan_with_storage(
        "vault-denial",
        unix_time_ms()?,
        OutputStorageMode::ExternalEncrypted,
    );
    let server = tokio::spawn(async move {
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            let (mut stream, _) = listener.accept().await?;
            let header_bytes = stream.read_u32().await?;
            assert!(header_bytes > 0 && header_bytes <= 64 * 1024);
            let mut header = vec![0; usize::try_from(header_bytes)?];
            stream.read_exact(&mut header).await?;
            let header: serde_json::Value = serde_json::from_slice(&header)?;
            let plaintext_bytes = stream.read_u64().await?;
            assert!(plaintext_bytes > 0 && plaintext_bytes <= 1024 * 1024);
            let mut plaintext = vec![0; usize::try_from(plaintext_bytes)?];
            stream.read_exact(&mut plaintext).await?;
            assert_eq!(plaintext, VAULT_SENTINEL.as_bytes());
            let response = serde_json::to_vec(&serde_json::json!({
                "schema_version": 1,
                "request_id": header["request_id"],
                "execution_binding_digest": header["execution_binding_digest"],
                "policy_id": header["policy_id"],
                "encryption_key_id": header["encryption_key_id"],
                "store_namespace": header["store_namespace"],
                "output_digest": header["output_digest"],
                "delete_after_unix_ms": header["delete_after_unix_ms"],
                "protected": null,
                "denial_reason": format!("untrusted denial echoes {VAULT_SENTINEL}"),
            }))?;
            stream.write_u32(u32::try_from(response.len())?).await?;
            stream.write_all(&response).await?;
            stream.flush().await?;
            Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
        })
        .await?
    });
    let protector = crate::UnixOutputProtector::from_config(crate::UnixOutputProtectorConfig {
        vault_socket: socket,
        vault_uid: rustix::process::geteuid().as_raw(),
        vault_timeout_ms: 5_000,
    })?;
    let result = protector
        .protect(&plan, VAULT_SENTINEL.as_bytes(), unix_time_ms()?)
        .await;
    assert_eq!(result.unwrap_err(), "output vault denied encryption");
    server.await??;
    directory.close()?;
    Ok(())
}

#[tokio::test]
async fn direct_actor_authorized_settlement_protects_provider_reason_and_reopens() -> Result<()> {
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    use std::sync::Arc;

    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("actor-provider-reason.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8)?;
    let mut handle = actor.handle();
    let plan = fixture::plan("actor-reason", unix_time_ms()?);
    let mut control = NativeRunControl::Authorized {
        control: &mut handle,
        authority: NativeExecutionAuthority {
            plan: &plan,
            output_protector: None,
        },
    };
    let reserved = control
        .reserve_native(
            fixture::request("actor-reason"),
            /*maximum_in_flight*/ 1,
        )
        .await?;
    control.bind_execution(reserved).await?;
    let (_, abort) = control
        .dispatch_native_with_pre_effect_abort(
            "actor-reason",
            fixture::dispatch("thread-actor-reason"),
        )
        .await?;
    drop(abort);
    control
        .native_started("actor-reason", "turn-actor-reason".to_string())
        .await?;

    let mut raw = fixture::terminal_output("thread-actor-reason", "turn-actor-reason", "");
    raw.boundary_status = NativeBoundaryStatus::TimedOut;
    raw.stop_reason = Some(PROVIDER_REASON_SENTINEL.to_string());
    // Call the public actor directly, bypassing NativeRunControl's backend.
    let record = handle
        .settle_authorized(
            "actor-reason".to_string(),
            Arc::new(plan.clone()),
            unix_time_ms()?,
            raw.clone(),
            /*protected_output*/ None,
        )
        .await?;
    let mut expected = raw.clone();
    expected.stop_reason = Some(WITHHELD_REASON.to_string());
    assert_eq!(record.observation, Some(expected));
    assert_eq!(record.state, NativeReservationState::Released);
    assert!(!record.observation.as_ref().unwrap().succeeded());
    assert!(record.protected_output.is_none());
    let bytes = handle.metrics(unix_time_ms()?).await?.journal_bytes;
    assert_eq!(
        handle
            .settle_authorized(
                "actor-reason".to_string(),
                Arc::new(plan.clone()),
                unix_time_ms()?,
                raw,
                /*protected_output*/ None,
            )
            .await?,
        record,
    );
    assert_eq!(handle.metrics(unix_time_ms()?).await?.journal_bytes, bytes);
    for reason in [None, Some(PROVIDER_REASON_SENTINEL.to_string())] {
        let mut recovered =
            fixture::terminal_output("thread-actor-reason", "turn-actor-reason", "");
        recovered.stop_reason = reason;
        // Exercise the real recovery composition of fresh provider metadata
        // with the previous durable stop classification.
        super::super::retain_reconciled_native_facts(&mut recovered, record.observation.as_ref());
        assert!(
            recovered
                .stop_reason
                .as_ref()
                .unwrap()
                .contains(WITHHELD_REASON)
        );
        assert_eq!(
            handle
                .settle_authorized(
                    "actor-reason".to_string(),
                    Arc::new(plan.clone()),
                    unix_time_ms()?,
                    recovered,
                    /*protected_output*/ None,
                )
                .await?,
            record,
        );
        assert_eq!(handle.metrics(unix_time_ms()?).await?.journal_bytes, bytes);
    }
    assert!(!serde_json::to_string(&record)?.contains(PROVIDER_REASON_SENTINEL));
    drop(handle);
    actor.shutdown().await?;
    assert!(!std::fs::read_to_string(&journal)?.contains(PROVIDER_REASON_SENTINEL));
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("actor-reason"), Some(&record));
    drop(reopened);
    directory.close()?;
    Ok(())
}

#[tokio::test]
async fn authorized_pre_cleanup_checkpoint_keeps_usage_and_refusal_without_plaintext() -> Result<()>
{
    for boundary in [
        NativeBoundaryStatus::TimedOut,
        NativeBoundaryStatus::Cancelled,
        NativeBoundaryStatus::Quarantined,
    ] {
        let directory = tempfile::tempdir()?;
        let journal = directory.path().join("pre-cleanup.journal");
        let actor = NativeJournalWriterActor::spawn(journal.clone(), 64)?;
        let mut handle = actor.handle();
        let plan = fixture::plan("pre-cleanup", unix_time_ms()?);
        let mut control = NativeRunControl::Authorized {
            control: &mut handle,
            authority: NativeExecutionAuthority {
                plan: &plan,
                output_protector: None,
            },
        };
        let record = control
            .reserve_native(fixture::request("pre-cleanup"), 1)
            .await?;
        control.bind_execution(record).await?;
        let (_, abort) = control
            .dispatch_native_with_pre_effect_abort(
                "pre-cleanup",
                fixture::dispatch("thread-pre-cleanup"),
            )
            .await?;
        drop(abort);
        control
            .native_started("pre-cleanup", "turn-pre-cleanup".to_string())
            .await?;
        let mut partial = fixture::terminal_output(
            "thread-pre-cleanup",
            "turn-pre-cleanup",
            "pre-cleanup-private-text",
        );
        partial.status = NativeRunStatus::Indeterminate;
        partial.terminal_observed = false;
        partial.boundary_status = boundary;
        partial.observed_output_tokens = Some(17);
        partial.stop_reason = Some("pre-cleanup-provider-private-reason".to_string());
        partial.codex_terminal_correlation_digest = None;
        let recorded = control
            .settle_observation_before_cleanup("pre-cleanup", partial)
            .await?;
        let observed = recorded
            .observation
            .as_ref()
            .ok_or("pre-cleanup observation missing")?;
        assert_eq!(recorded.state, NativeReservationState::Indeterminate);
        assert_eq!(observed.boundary_status, boundary);
        assert_eq!(observed.observed_output_tokens, Some(17));
        assert_eq!(
            observed.owner_authority,
            NativeOwnerAuthority::ObservedReady
        );
        assert!(!observed.terminal_observed);
        assert!(!observed.succeeded());
        assert!(observed.output.is_empty());
        assert_eq!(
            observed.stop_reason.as_deref(),
            Some("native execution stop reason withheld by output policy"),
        );
        assert!(recorded.protected_output.is_none());
        let recorded = control.cancel_native("pre-cleanup").await?;
        assert_eq!(recorded.state, NativeReservationState::Cancelling);
        assert!(recorded.cancel_requested);
        drop(handle);
        actor.shutdown().await?;
        let journal_bytes = std::fs::read_to_string(&journal)?;
        assert!(!journal_bytes.contains("pre-cleanup-private-text"));
        assert!(!journal_bytes.contains("pre-cleanup-provider-private-reason"));
        let mut reopened =
            codex_hepta_infer_core::durable_control::DurableInferenceControl::open(&journal, 64)?;
        assert_eq!(reopened.native_record("pre-cleanup"), Some(&recorded));
        assert!(matches!(
            reopened.reserve_native(fixture::request("competing-after-crash"), 1),
            Err(codex_hepta_infer_core::durable_control::Error::CapacityExceeded)
        ));
        drop(reopened);
        directory.close()?;
    }
    Ok(())
}
