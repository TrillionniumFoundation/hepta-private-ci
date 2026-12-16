use pretty_assertions::assert_eq;
use crate::NativeJournalWriterActor;
use super::NativeExecutionAuthority;
use super::NativeRunControl;
use super::Result;
use super::unix_time_ms;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;

#[path = "control_actor_signed_fixture.rs"]
mod fixture;

#[tokio::test]
async fn authorized_request_and_exact_dispatch_fail_before_unrelated_effects() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let actor = NativeJournalWriterActor::spawn(directory.path().join("journal"), 64)?;
    let mut handle = actor.handle();
    let plan = fixture::plan("exact", unix_time_ms()?);
    let mut control = NativeRunControl::Authorized {
        control: &mut handle,
        authority: NativeExecutionAuthority { plan: &plan, output_protector: None },
    };
    let mut wrong = fixture::request("exact");
    wrong.payload_digest = "9".repeat(64);
    assert!(control.reserve_native(wrong, 1).await.is_err());
    assert!(control.native_record("exact").await?.is_none());
    let record = control.reserve_native(fixture::request("exact"), 1).await?;
    assert!(control.bind_execution(record).await?.execution_binding.is_some());
    let dispatch = fixture::dispatch("thread-exact");
    let (_, abort) = control.dispatch_native_with_pre_effect_abort("exact", dispatch.clone()).await?;
    control.verify_dispatch("exact", &dispatch).await?;
    let mut drifted = dispatch;
    drifted.context_digest = "b".repeat(64);
    assert!(control.verify_dispatch("exact", &drifted).await.is_err());
    let stopped = control.abort_native_before_effect(abort, "no effect was sent".to_string()).await?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.pre_dispatch_stop.as_deref(), Some("no effect was sent"));
    drop(control);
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
            authority: NativeExecutionAuthority { plan: &plan, output_protector: None },
        };
        let record = control.reserve_native(fixture::request("settled"), 1).await?;
        control.bind_execution(record).await?;
        let (_, abort) = control.dispatch_native_with_pre_effect_abort(
            "settled", fixture::dispatch("thread-settled"),
        ).await?;
        drop(abort);
        control.native_started("settled", "turn-1".to_string()).await?;
        if cancelled { control.cancel_native("settled").await?; }
        let plaintext = "only the fresh successful caller may receive this text";
        let record = control.settle_native(
            "settled", fixture::terminal_output("thread-settled", "turn-1", plaintext),
        ).await?;
        assert!(record.protected_output.is_some());
        assert!(record.observation.as_ref().is_some_and(|output|
            output.output.starts_with("hepta-protected-output-v1:")
                && !output.output.contains(plaintext)
        ));
        let live = super::super::control::normalized_live_output(record, Some(plaintext.to_string()))?;
        assert_eq!(live.succeeded(), !cancelled);
        if cancelled {
            assert_eq!(live.boundary_status, NativeBoundaryStatus::Cancelled);
            assert!(live.output.is_empty());
        } else { assert_eq!(live.output, plaintext); }
        assert!(!std::fs::read_to_string(&journal)?.contains(plaintext));
        drop(control);
        drop(handle);
        actor.shutdown().await?;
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
        authority: NativeExecutionAuthority { plan: &plan, output_protector: None },
    };
    let record = control.reserve_native(fixture::request("lost"), 1).await?;
    control.bind_execution(record).await?;
    let (_, abort) = control.dispatch_native_with_pre_effect_abort(
        "lost", fixture::dispatch("thread-lost"),
    ).await?;
    drop(abort);
    control.native_started("lost", "turn-1".to_string()).await?;
    let mut partial = fixture::terminal_output("thread-lost", "turn-1", "partial-private-text");
    partial.status = NativeRunStatus::Indeterminate;
    partial.terminal_observed = false;
    partial.boundary_status = NativeBoundaryStatus::Quarantined;
    partial.owner_authority = NativeOwnerAuthority::Lost { reason: "owner changed".to_string() };
    partial.codex_terminal_correlation_digest = None;
    let recorded = control.settle_owner_loss("lost", partial).await?;
    assert!(recorded.observation.as_ref().is_some_and(|output|
        output.output.is_empty() && matches!(output.owner_authority, NativeOwnerAuthority::Lost { .. })
    ));
    let settled = control.settle_native(
        "lost", fixture::terminal_output("thread-lost", "turn-1", "later-private-text"),
    ).await?;
    let output = super::super::control::normalized_live_output(settled, Some("later-private-text".to_string()))?;
    assert!(matches!(output.owner_authority, NativeOwnerAuthority::Lost { .. }));
    assert_eq!(output.boundary_status, NativeBoundaryStatus::Quarantined);
    assert!(!output.succeeded());
    assert!(output.output.is_empty());
    let journal_text = std::fs::read_to_string(&journal)?;
    assert!(!journal_text.contains("partial-private-text"));
    assert!(!journal_text.contains("later-private-text"));
    drop(control);
    drop(handle);
    actor.shutdown().await?;
    directory.close()?;
    Ok(())
}

#[test]
fn output_protection_failure_keeps_terminal_and_owner_loss_facts() {
    let mut observed = fixture::terminal_output("thread-protection", "turn-1", "private-text");
    observed.owner_authority = NativeOwnerAuthority::Lost { reason: "owner changed".to_string() };
    observed.stop_reason = Some("original stop".to_string());
    let quarantined = super::quarantine_output_protection_failure(observed.clone(), "vault unavailable");
    assert!(quarantined.terminal_observed);
    assert_eq!(quarantined.status, observed.status);
    assert_eq!(quarantined.owner_authority, observed.owner_authority);
    assert_eq!(quarantined.codex_terminal_correlation_digest, observed.codex_terminal_correlation_digest);
    assert_eq!(quarantined.observed_output_tokens, observed.observed_output_tokens);
    assert_eq!(quarantined.boundary_status, NativeBoundaryStatus::Quarantined);
    assert!(quarantined.output.is_empty());
    assert!(!quarantined.succeeded());
    assert!(quarantined.stop_reason.as_ref().is_some_and(|reason|
        reason.contains("original stop") && reason.contains("vault unavailable")
    ));
}
